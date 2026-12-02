export interface Env {
  ASSETS: Fetcher;
  AI: Ai;
  RATE_KV: KVNamespace;
  SUPABASE_URL: string;
  SUPABASE_SERVICE_ROLE_KEY: string;
  EVAL_API_TOKEN?: string;
  RERANK_ENABLED?: string;
  LLM_MODEL?: string;
  DAILY_QUERY_LIMIT?: string;
}

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization",
};

type ChunkHit = {
  chunk_id: string;
  doc_no: string;
  title: string;
  article_no: string;
  item_code?: string;
  page_number?: number;
  page_label?: string;
  body_text: string;
};

async function embed(ai: Ai, text: string): Promise<number[]> {
  const res = await ai.run("@cf/baai/bge-m3", { text: [text.slice(0, 800)] });
  const row = Array.isArray(res) ? res[0] : (res as { data?: number[][] }).data?.[0];
  if (!row) throw new Error("embedding_failed");
  return row as number[];
}

async function supabaseRpc(env: Env, name: string, body: Record<string, unknown>) {
  const url = `${env.SUPABASE_URL.replace(/\/$/, "")}/rest/v1/rpc/${name}`;
  const r = await fetch(url, {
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
  if (!r.ok) throw new Error(`supabase_${r.status}`);
  return (await r.json()) as ChunkHit[];
}

async function rerank(env: Env, ai: Ai, query: string, hits: ChunkHit[]): Promise<ChunkHit[]> {
  if ((env.RERANK_ENABLED || "1") === "0") return hits;
  const pairs = hits.slice(0, 20).map((h) => ({
    query,
    passage: `${h.title} ${h.article_no}\n${h.body_text}`.slice(0, 900),
  }));
  let scores: number[] = [];
  try {
    const res = await ai.run("@cf/baai/bge-reranker-base", { pairs });
    scores = (res as { scores?: number[] }).scores || (res as number[]);
  } catch {
    return hits;
  }
  const order = hits
    .slice(0, pairs.length)
    .map((h, i) => ({ h, s: Number(scores[i] ?? 0) }))
    .sort((a, b) => b.s - a.s)
    .map((x) => x.h);
  return [...order, ...hits.slice(pairs.length)];
}

async function hybridSearch(env: Env, query: string, topK = 8): Promise<ChunkHit[]> {
  const qv = await embed(env.AI, query);
  let hits = await supabaseRpc(env, "hybrid_search", {
    query_text: query,
    query_embedding: qv,
    match_count: 30,
    include_finance: false,
  });
  const rerankOn = (env.RERANK_ENABLED || "1") !== "0";
  if (rerankOn) hits = await rerank(env, env.AI, query, hits);
  return hits.slice(0, topK);
}

function cite(h: ChunkHit): string {
  const page = h.page_label || (h.page_number != null ? `p.${h.page_number}` : "");
  const item = h.item_code ? ` · ${h.item_code}` : "";
  return `[${h.doc_no} · ${h.title} · ${h.article_no || ""}${item} · ${page}]`;
}

async function answerLlm(env: Env, query: string, hits: ChunkHit[]): Promise<string> {
  const ctx = hits
    .map((h, i) => `(${i + 1}) ${cite(h)}\n${h.body_text.slice(0, 600)}`)
    .join("\n\n");
  const model = env.LLM_MODEL || "@cf/google/gemma-3-26b-it";
  const prompt = `당신은 한국 정보보호 공식 문서만 근거로 답합니다. 근거 밖 내용 금지.
질문: ${query}

근거:
${ctx}

규칙: 답변 끝에 사용한 인용을 [문서번호 · 문서명 · 조문/쪽] 형식으로 나열. 없으면 "문서에서 찾지 못했습니다"만 출력.`;
  const out = await env.AI.run(model, {
    messages: [{ role: "user", content: prompt }],
    max_tokens: 700,
  });
  const text = (out as { response?: string }).response || String(out);
  return text.trim();
}

async function rateLimit(env: Env, ip: string): Promise<boolean> {
  const limit = parseInt(env.DAILY_QUERY_LIMIT || "40", 10);
  const day = new Date().toISOString().slice(0, 10);
  const key = `d:${day}:${ip}`;
  const cur = parseInt((await env.RATE_KV.get(key)) || "0", 10);
  if (cur >= limit) return false;
  await env.RATE_KV.put(key, String(cur + 1), { expirationTtl: 86400 });
  return true;
}

const EVAL_QUESTIONS = [
  { id: "S1", q: "개인정보 처리방침에는 어떤 내용이 반드시 들어가야 해?" },
  { id: "S2", q: "만 14세 미만 아이 개인정보를 받으려면 누구 동의가 필요해?" },
  { id: "S3", q: "주민등록번호는 어떤 경우에만 처리할 수 있어?" },
  { id: "eval1", q: "개인정보 유출 신고 기한은?" },
];

async function handleChat(req: Request, env: Env): Promise<Response> {
  const ip = req.headers.get("CF-Connecting-IP") || "anon";
  if (!(await rateLimit(env, ip))) {
    return json({ error: "daily_limit", message: "오늘 질문 가능 횟수를 모두 사용했어요. 내일 다시 이용해 주세요." }, 429);
  }
  const { query } = (await req.json()) as { query?: string };
  if (!query?.trim()) return json({ error: "empty_query" }, 400);
  try {
    const hits = await hybridSearch(env, query.trim());
    if (!hits.length) {
      return json({ answer: "문서에서 찾지 못했습니다.", hits: [], citations: [] });
    }
    let answer: string;
    try {
      answer = await answerLlm(env, query, hits);
    } catch (e) {
      answer =
        "AI 일일 한도(Workers AI neurons)에 도달했을 수 있어요. 잠시 후 다시 시도하거나, 아래 근거만 참고해 주세요.";
    }
    return json({
      answer,
      hits: hits.map((h) => ({
        ...h,
        body_text: h.body_text.slice(0, 1200),
        citation: cite(h),
      })),
    });
  } catch (err) {
    const msg = String(err);
    if (msg.includes("embedding") || msg.includes("neuron")) {
      return json(
        {
          error: "ai_quota",
          message:
            "무료 Workers AI 한도(하루 약 10,000 neurons)를 초과했을 수 있습니다. 내일 다시 시도하거나 근거 검색만 이용해 주세요.",
        },
        503,
      );
    }
    return json({ error: "search_failed", message: "검색 중 오류가 발생했습니다." }, 500);
  }
}

async function handleEval(req: Request, env: Env): Promise<Response> {
  const auth = req.headers.get("Authorization") || "";
  const token = env.EVAL_API_TOKEN;
  if (!token || auth !== `Bearer ${token}`) return json({ error: "unauthorized" }, 401);
  const out: Record<string, unknown> = {};
  for (const item of EVAL_QUESTIONS) {
    const hits = await hybridSearch(env, item.q, 5);
    out[item.id] = { top5: hits.map((h) => ({ chunk_id: h.chunk_id, citation: cite(h) })) };
  }
  return json(out);
}

function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json", ...CORS },
  });
}

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
    if (url.pathname === "/api/chat" && req.method === "POST") return handleChat(req, env);
    if (url.pathname === "/api/eval" && req.method === "POST") return handleEval(req, env);
    if (url.pathname.startsWith("/api/")) return json({ error: "not_found" }, 404);
    return env.ASSETS.fetch(req);
  },
  async scheduled(_: ScheduledEvent, env: Env, ctx: ExecutionContext) {
    ctx.waitUntil(
      (async () => {
        try {
          await supabaseRpc(env, "hybrid_search", {
            query_text: "ping",
            query_embedding: await embed(env.AI, "ping"),
            match_count: 1,
            include_finance: false,
          });
        } catch {
          /* keepalive best-effort */
        }
      })(),
    );
  },
};