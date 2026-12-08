// 정보보호 RAG 웹 Worker (2026-12-05 v2)
// 흐름: 질문 → 질문 정리(구어 치환·조사 제거) → [벡터 검색 + 키워드 검색] → RRF 결합 → 상위 6개 근거 → LLM 답변(근거 번호 인용, 화면 표시도 6개)
// 비밀값(SUPABASE_SERVICE_ROLE_KEY, EVAL_TOKEN)은 Cloudflare 대시보드 비밀로만 둔다.

export interface Env {
  ASSETS: Fetcher;
  AI: Ai;
  SUPABASE_URL: string;
  SUPABASE_SERVICE_ROLE_KEY: string;
  EVAL_TOKEN?: string;
  EVAL_API_TOKEN?: string;
  LLM_MODEL?: string;
  DAILY_QUERY_LIMIT?: string;
  MINUTE_QUERY_LIMIT?: string;
}

type Chunk = {
  chunk_id: string;
  doc_no: string;
  doc_type?: string;
  title: string;
  article_no?: string;
  article_heading?: string;
  section_path?: string;
  item_code?: string;
  page_label?: string;
  page_number?: number;
  source_priority?: string;
  body_text: string;
};

type SearchOpts = {
  mode?: "hybrid" | "vec" | "kw";
  wv?: number;
  wk?: number;
  repl?: boolean;
  k?: number;
  rerank?: boolean;
  src?: number; // 원문 가중치
  div?: number; // 문서당 최대 상위 노출 수
};

type Scored = { chunk_id: string; score: number; vec_rank?: number; kw_rank?: number; sim?: number };

const SECURITY_HEADERS: Record<string, string> = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "DENY",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
};

// ---------- 질문 정리 ----------

// 일반 구어 → 문서 용어 치환 (질문별 규칙이 아닌 일반 용어 사전)
const REPLACEMENTS: [string, string][] = Object.entries({
  "비번": "비밀번호",
  "패스워드": "비밀번호",
  "개인정보 털렸어요": "개인정보 유출 통지 신고",
  "유출 신고": "유출 통지 신고",
  "해킹 당했어요": "침해사고 신고",
  "보안 점검": "취약점 분석 평가",
  "CCTV": "영상정보처리기기 CCTV",
  "망 분리": "망분리",
  "개인정보 취급자": "개인정보취급자",
  "DB에 저장": "저장 일방향 암호화",
  "처리방침": "개인정보 처리방침",
  "14세 미만": "만 14세 미만 아동",
});

const JOSA = [
  "으로부터", "에서부터", "이라는", "이라고", "에게서", "한테서", "으로서", "으로써", "에서는", "에서도", "으로는", "이라면",
  "에게는", "까지는", "부터는", "이에요", "이어야", "이랑", "에서", "에게", "한테", "까지", "부터", "보다", "처럼", "마다",
  "으로", "이나", "이란", "이며", "이고", "에는", "에도", "와는", "과는", "로는", "라는", "라면", "하고", "예요",
  "은", "는", "이", "가", "을", "를", "에", "의", "와", "과", "도", "만", "로", "나", "란", "랑", "께",
];
const ENDINGS = [
  "하려면", "하려고", "해야하나요", "해야하나", "해야해", "해야돼", "해야", "하나요", "합니까", "하는지", "하는데", "하는", "하면", "하고",
  "할때", "할", "해요", "해도", "했을", "했어", "해", "한", "됐을", "되나요", "되면", "되는", "돼", "된", "될",
  "받으려면", "받으면", "받을", "받아야", "보내려면", "넘길", "넘기면", "있어", "있나요", "있는", "없어", "생기면", "알려야",
];
const STOP = new Set([
  "어떤", "어떻게", "무엇", "무엇을", "뭐야", "뭐", "뭘", "있어", "있나요", "해야", "하나요", "경우", "경우에", "때", "수", "것", "꼭", "반드시",
  "우리", "내", "제가", "저는", "알려줘", "알려", "주세요", "관련", "대해", "대한", "좀", "그", "이", "저", "왜", "언제", "어디", "누가", "누구",
  "할", "하는", "되는", "같은", "등", "및", "또는", "그리고", "얼마", "얼마나", "몇", "가요", "인가요", "건", "거", "게", "뭔가요", "있을까",
]);

function stripSuffix(w: string): string {
  let cur = w;
  for (let pass = 0; pass < 2; pass++) {
    let changed = false;
    for (const e of ENDINGS) {
      if (cur.length > e.length + 1 && cur.endsWith(e)) { cur = cur.slice(0, -e.length); changed = true; break; }
    }
    for (const j of JOSA) {
      if (cur.length > j.length + 1 && cur.endsWith(j)) { cur = cur.slice(0, -j.length); changed = true; break; }
    }
    if (!changed) break;
  }
  return cur;
}

export function normalizeQuery(q: string, repl = true): string {
  let out = q.normalize("NFC").replace(/\s+/g, " ").trim();
  if (repl) for (const [a, b] of REPLACEMENTS) if (out.includes(a) && !out.includes(b)) out = out.replace(a, b);
  return out;
}

export function queryTerms(q: string): string[] {
  const raw = q.split(/[^0-9A-Za-z가-힣.\-]+/).filter(Boolean);
  const terms: string[] = [];
  for (let w of raw) {
    w = w.replace(/^[.\-]+|[.\-]+$/g, "");
    if (!w) continue;
    if (/[가-힣]/.test(w)) {
      if (STOP.has(w)) continue;
      const s = stripSuffix(w);
      if (s.length < 2 || STOP.has(s)) continue;
      terms.push(s);
    } else {
      const s = w.toLowerCase();
      if (s.length < 2 && !/^\d+$/.test(s)) continue;
      terms.push(s);
    }
  }
  return [...new Set(terms)].slice(0, 12);
}

const FINANCE_RE = /(전자금융|금융회사|금융기관|금융권|은행|카드사|보험사|증권|신용정보|전자지급|송금|핀테크|망분리 예외|금융보안|금감원|금융감독)/;

// ---------- 외부 호출 ----------

async function embed(env: Env, text: string): Promise<number[]> {
  let res: any;
  try {
    res = await env.AI.run("@cf/baai/bge-m3" as any, { text: [text.slice(0, 1000)] } as any);
  } catch (e) {
    throw new Error("embedding_failed: " + String(e).slice(0, 80));
  }
  const row = res?.data?.[0] ?? (Array.isArray(res) ? res[0] : undefined);
  if (!row) throw new Error("embedding_failed");
  return row as number[];
}

async function rpc<T>(env: Env, name: string, body: Record<string, unknown>): Promise<T> {
  const r = await fetch(`${env.SUPABASE_URL.replace(/\/$/, "")}/rest/v1/rpc/${name}`, {
    method: "POST",
    headers: {
      apikey: env.SUPABASE_SERVICE_ROLE_KEY,
      Authorization: `Bearer ${env.SUPABASE_SERVICE_ROLE_KEY}`,
      "Content-Type": "application/json",
      "Accept-Profile": "rag",
      "Content-Profile": "rag",
    },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`supabase_${name}_${r.status}`);
  return (await r.json()) as T;
}

// ---------- 검색 ----------

export async function search(env: Env, query: string, opts: SearchOpts = {}) {
  const t0 = Date.now();
  const mode = opts.mode ?? "hybrid";
  const wv = opts.wv ?? 1.0;
  const wk = opts.wk ?? 1.0;
  const k = Math.min(opts.k ?? 8, 20);
  const normalized = normalizeQuery(query, opts.repl ?? true);
  const terms = queryTerms(normalized);
  const includeFinance = FINANCE_RE.test(query);

  const [vec, kw] = await Promise.all([
    mode === "kw"
      ? Promise.resolve([] as { chunk_id: string; sim: number }[])
      : embed(env, normalized).then((qe) =>
          rpc<{ chunk_id: string; sim: number }[]>(env, "vec_search", {
            query_embedding: qe, match_count: 40, include_finance: includeFinance,
          })),
    mode === "vec" || terms.length === 0
      ? Promise.resolve([] as { chunk_id: string; score: number; matched: number }[])
      : rpc<{ chunk_id: string; score: number; matched: number }[]>(env, "kw_search", {
          terms, match_count: 40, include_finance: includeFinance,
        }),
  ]);

  const RRF_K = 60;
  const fused = new Map<string, Scored>();
  vec.forEach((v, i) => {
    const s = fused.get(v.chunk_id) ?? { chunk_id: v.chunk_id, score: 0 };
    s.score += wv / (RRF_K + i + 1);
    s.vec_rank = i + 1;
    s.sim = v.sim;
    fused.set(v.chunk_id, s);
  });
  kw.forEach((h, i) => {
    const s = fused.get(h.chunk_id) ?? { chunk_id: h.chunk_id, score: 0 };
    s.score += wk / (RRF_K + i + 1);
    s.kw_rank = i + 1;
    fused.set(h.chunk_id, s);
  });
  let ranked = [...fused.values()].sort((a, b) => b.score - a.score || a.chunk_id.localeCompare(b.chunk_id));

  if (opts.rerank) {
    const top = ranked.slice(0, 20);
    const rows = await rpc<Chunk[]>(env, "get_chunks", { ids: top.map((r) => r.chunk_id) });
    const byId = new Map(rows.map((r) => [r.chunk_id, r]));
    try {
      const res = (await env.AI.run("@cf/baai/bge-reranker-base" as any, {
        query: normalized,
        contexts: top.map((r) => ({ text: (byId.get(r.chunk_id)?.body_text ?? "").slice(0, 900) })),
        top_k: top.length,
      } as any)) as any;
      const sc = new Map<number, number>();
      for (const x of res?.response ?? []) sc.set(x.id, x.score);
      const re = top.map((r, i) => ({ r, s: sc.get(i) ?? -1 })).sort((a, b) => b.s - a.s).map((x) => x.r);
      ranked = [...re, ...ranked.slice(20)];
    } catch {
      /* 재정렬 실패 시 RRF 순서 유지 */
    }
  }

  // 원문(법령·고시) 우선 가중치와 문서 쏠림 완화 (질문별 규칙이 아닌 전체 공통 규칙)
  const pool = ranked.slice(0, 30);
  const rows = await rpc<Chunk[]>(env, "get_chunks", { ids: pool.map((r) => r.chunk_id) });
  const byId = new Map(rows.map((r) => [r.chunk_id, r]));
  const srcBoost = opts.src ?? 1.0;
  if (srcBoost !== 1.0) {
    for (const r of pool) if (byId.get(r.chunk_id)?.source_priority === "원문") r.score *= srcBoost;
    pool.sort((a, b) => b.score - a.score || a.chunk_id.localeCompare(b.chunk_id));
  }
  const maxPerDoc = opts.div ?? 99;
  const perDoc = new Map<string, number>();
  const picked: Scored[] = [];
  const rest: Scored[] = [];
  for (const r of pool) {
    const d = byId.get(r.chunk_id)?.doc_no ?? "";
    const n = perDoc.get(d) ?? 0;
    if (n < maxPerDoc) { picked.push(r); perDoc.set(d, n + 1); } else rest.push(r);
  }
  const topIds = [...picked, ...rest].slice(0, k);
  const hits = topIds
    .filter((r) => byId.has(r.chunk_id))
    .map((r) => ({ ...(byId.get(r.chunk_id) as Chunk), score: r.score, vec_rank: r.vec_rank, kw_rank: r.kw_rank, sim: r.sim }));
  const seen = new Set<string>();
  const uniq = hits.filter((h) => {
    const k = h.doc_no + "|" + cleanBody(h.body_text).slice(0, 100);
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
  hits.length = 0;
  hits.push(...uniq);
  const topSim = vec.length ? vec[0].sim : 0;
  return { hits, terms, normalized, includeFinance, topSim, ms: Date.now() - t0 };
}

// ---------- 답변 ----------

// 일부 가이드 문서는 조문 번호 자리에 문장 조각이 들어 있어, 짧은 번호형 값만 표시한다
function shortArt(a?: string): string {
  const s = (a ?? "").replace(/\s+/g, " ").trim();
  return s.length > 0 && s.length <= 22 ? s : "";
}

function citeLabel(h: Chunk): string {
  const art = shortArt(h.article_no);
  const page = h.page_label ? `${h.page_label}쪽` : h.page_number != null ? `PDF ${h.page_number}쪽` : "";
  return [h.title, art, page].filter(Boolean).join(" · ");
}

function cleanBody(t: string): string {
  return t.replace(/^\[\d+\][^\n]*\n+/, "").replace(/[\u0007\u000b\f]/g, "").replace(/\n{2,}/g, "\n").trim();
}

const SYSTEM_PROMPT = `너는 한국 정보보호·개인정보보호 공식 문서(법령, 고시, 정부 가이드) 검색 도우미다.
반드시 아래 [근거]에 적힌 내용만 사용해서 한국어로 답한다. 근거에 없는 내용은 추측하지 않는다.
답변 형식:
- 첫 줄에 핵심 답을 1~2문장으로 쓴다.
- 이어서 필요한 경우 요점을 "- "로 시작하는 짧은 목록 2~5개로 정리한다.
- 문장 끝에 사용한 근거 번호를 [1], [2]처럼 붙인다. 번호는 [근거]의 번호만 쓴다.
- 법령 조문 번호(예: 제30조)가 근거에 있으면 함께 밝힌다.
- 근거로 답할 수 없으면 "제공된 문서에서 근거를 찾지 못했습니다."라고만 쓴다.
- 근거 원문이 "권고", "예시", "~할 수 있다"라고 쓰면 의무("해야 한다")로 바꾸지 말고 그대로 쓴다.
- 근거에 항목이 여러 개 나열되어 있으면 빠뜨리지 말고 모두 쓴다(최대 8개).
- 질문에 조건이 있는 규정(대상, 예외, 전제 조건)이면 그 조건을 먼저 밝힌다.
- 근거에 서로 다른 기준이 있으면 하나만 고르지 말고 구분해서 쓴다.
- 인사말, 면책 문구, 마크다운 제목(#)은 쓰지 않는다.`;

async function answer(env: Env, query: string, hits: Chunk[], model?: string) {
  const ctx = hits
    .slice(0, 6)
    .map((h, i) => `[${i + 1}] ${citeLabel(h)}\n${cleanBody(h.body_text).slice(0, 1500)}`)
    .join("\n\n");
  const m = model || env.LLM_MODEL || "@cf/mistralai/mistral-small-3.1-24b-instruct";
  const out = (await env.AI.run(m as any, {
    messages: [
      { role: "system", content: SYSTEM_PROMPT },
      { role: "user", content: `[근거]\n${ctx}\n\n[질문]\n${query}` },
    ],
    max_tokens: 700,
    temperature: 0.2,
  } as any)) as any;
  let text: unknown =
    out?.response ?? out?.choices?.[0]?.message?.content ?? out?.output_text ?? (typeof out === "string" ? out : "");
  if (typeof text !== "string") text = JSON.stringify(text);
  const clean = (text as string).replace(/<think>[\s\S]*?<\/think>/g, "").trim();
  return { text: clean, model: m };
}

// ---------- 핸들러 ----------

function json(data: unknown, status = 200, extra: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...SECURITY_HEADERS, ...extra },
  });
}

async function readQuery(req: Request): Promise<string | null> {
  if (Number(req.headers.get("Content-Length") || 0) > 4096) return null;
  try {
    const body = (await req.json()) as { query?: unknown };
    if (typeof body.query !== "string") return null;
    const q = body.query.trim();
    if (!q || q.length > 300) return null;
    return q;
  } catch {
    return null;
  }
}

async function sha(s: string): Promise<string> {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("sr1:" + s));
  return [...new Uint8Array(buf)].slice(0, 12).map((b) => b.toString(16).padStart(2, "0")).join("");
}

function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

async function allow(env: Env, req: Request): Promise<boolean> {
  const raw = req.headers.get("CF-Connecting-IP") || "anon";
  // IPv6는 /64로 묶고, 저장 전 SHA-256 해시(원문 IP는 DB에 남기지 않음)
  const ip = await sha(raw.includes(":") ? raw.split(":").slice(0, 4).join(":") : raw);
  try {
    return await rpc<boolean>(env, "check_and_inc_rate", {
      p_ip: ip,
      p_daily_limit: parseInt(env.DAILY_QUERY_LIMIT || "40", 10),
      p_per_minute_limit: parseInt(env.MINUTE_QUERY_LIMIT || "6", 10),
    });
  } catch (e) {
    console.error("rate_limit_check_failed", String(e)); // 장애 시 서비스는 유지(fail-open)하되 로그를 남김
    return true;
  }
}

const NOT_FOUND_SIM = 0.55; // 개발 질문 최저 0.618, 범위 밖 질문(점심·날씨·코딩) 최고 0.493 사이

// 2026-12-05 웹 측정(개발용 48문항)으로 정한 기본값: 벡터 검색 + 원문(법령·고시) 가중치 1.2
// 키워드 검색(wk)은 한국어 조사 처리 한계로 상위 3 정확도를 낮춰 기본에서 제외(ablation용으로만 유지)
const DEFAULT_OPTS: SearchOpts = { mode: "vec", src: 1.2, k: 8 };

function publicHit(h: Chunk) {
  return {
    chunk_id: h.chunk_id,
    doc_no: h.doc_no,
    title: h.title,
    doc_type: h.doc_type,
    source_priority: h.source_priority,
    article_no: shortArt(h.article_no),
    article_heading: (h.article_heading ?? "").slice(0, 40),
    page_label: h.page_label,
    page_number: h.page_number,
    cite: citeLabel(h),
    text: cleanBody(h.body_text).slice(0, 1600),
  };
}

async function handleAsk(req: Request, env: Env, withAnswer: boolean): Promise<Response> {
  const q = await readQuery(req);
  if (!q) return json({ error: "bad_query", message: "질문을 1~300자로 입력해 주세요." }, 400);
  if (!(await allow(env, req))) {
    return json({ error: "rate_limited", message: "질문이 너무 많아요. 1분 뒤 다시 시도하거나 내일 이용해 주세요. (1분 6회, 하루 40회)" }, 429);
  }
  const t0 = Date.now();
  let s;
  try {
    s = await search(env, q, DEFAULT_OPTS);
  } catch (e) {
    const msg = String(e);
    if (msg.includes("embedding") || msg.includes("AiError") || msg.includes("neuron")) {
      return json({ error: "ai_quota", message: "무료 AI 사용량을 모두 썼어요. 내일(오전 9시 이후) 다시 시도해 주세요." }, 503);
    }
    return json({ error: "search_failed", message: "검색 중 오류가 발생했어요. 잠시 후 다시 시도해 주세요." }, 500);
  }
  const outOfScope = s.topSim < NOT_FOUND_SIM;
  // 화면에 보여 주는 근거는 LLM이 실제로 읽은 상위 6개와 같게 맞춘다(안내 문구의 "근거 N개"와 일치)
  const hits = (withAnswer ? s.hits.slice(0, 6) : s.hits).map(publicHit);
  let ans = "";
  let model = "";
  let answerError = "";
  if (withAnswer && !outOfScope && s.hits.length) {
    try {
      const a = await answer(env, q, s.hits);
      ans = a.text;
      model = a.model;
    } catch {
      answerError = "AI 답변 생성 한도에 도달했어요. 아래 근거 문서를 참고해 주세요.";
    }
  }
  return json({
    query: q,
    answer: outOfScope ? "" : ans,
    out_of_scope: outOfScope,
    answer_error: answerError,
    model,
    hits: outOfScope ? [] : hits,
    meta: { search_ms: s.ms, total_ms: Date.now() - t0, terms: s.terms, finance: s.includeFinance },
  });
}

async function handleEval(req: Request, env: Env): Promise<Response> {
  const token = env.EVAL_TOKEN || env.EVAL_API_TOKEN;
  if (!token || !safeEqual(req.headers.get("Authorization") || "", `Bearer ${token}`)) return json({ error: "unauthorized" }, 401);
  let body: {
    questions: { id: string; query: string }[];
    opts?: SearchOpts;
    answer_model?: string;
    with_answer?: boolean;
  };
  try {
    body = await req.json();
  } catch {
    return json({ error: "bad_request" }, 400);
  }
  if (!Array.isArray(body.questions)) return json({ error: "bad_request" }, 400);
  const out: unknown[] = [];
  for (const item of body.questions.slice(0, 12)) {
    const t = Date.now();
    try {
      const s = await search(env, item.query, { ...(body.opts || {}), k: 8 });
      let ans: string | undefined;
      if (body.with_answer) {
        try {
          ans = (await answer(env, item.query, s.hits, body.answer_model)).text;
        } catch (e) {
          ans = "ERR " + String(e);
        }
      }
      out.push({
        id: item.id,
        ms: Date.now() - t,
        terms: s.terms,
        topSim: s.topSim,
        answer: ans,
        hits: s.hits.map((h) => ({
          chunk_id: h.chunk_id, doc_no: h.doc_no, article_no: h.article_no, vec_rank: h.vec_rank, kw_rank: h.kw_rank,
          text: h.body_text.slice(0, 3000),
        })),
      });
    } catch (e) {
      out.push({ id: item.id, error: "failed" });
    }
  }
  return json(out);
}

let docCache: { at: number; data: unknown } | null = null;

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    if (url.pathname === "/api/ask" && req.method === "POST") return handleAsk(req, env, true);
    if (url.pathname === "/api/search" && req.method === "POST") return handleAsk(req, env, false);
    if (url.pathname === "/api/eval" && req.method === "POST") return handleEval(req, env);
    if (url.pathname === "/api/docs" && req.method === "GET") {
      try {
        if (!docCache || Date.now() - docCache.at > 3600_000) {
          docCache = { at: Date.now(), data: await rpc(env, "doc_list", {}) };
        }
        return json(docCache.data, 200, { "Cache-Control": "public, max-age=3600" });
      } catch {
        return json({ error: "docs_failed" }, 500);
      }
    }
    if (url.pathname === "/api/health") return json({ ok: true });
    if (url.pathname.startsWith("/api/")) return json({ error: "not_found" }, 404);
    return env.ASSETS.fetch(req); // 정적 파일 보안 헤더는 public/_headers에서 설정
  },
  async scheduled(_e: ScheduledEvent, env: Env, ctx: ExecutionContext) {
    // Supabase 무료 프로젝트 7일 무활동 일시정지 방지
    ctx.waitUntil(rpc(env, "doc_list", {}).then(() => undefined).catch(() => undefined));
  },
};
