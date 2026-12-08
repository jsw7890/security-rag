"use strict";
(() => {
  const EXAMPLES = {
    "개인정보": [
      "개인정보 처리방침에는 어떤 내용이 반드시 들어가야 해?",
      "만 14세 미만 아이 개인정보를 받으려면 누구 동의가 필요해?",
      "주민등록번호는 어떤 경우에만 처리할 수 있어?",
      "개인정보를 해외로 보내려면 어떻게 해야 해?",
    ],
    "안전조치": [
      "회원 비밀번호는 DB에 어떻게 저장해야 해?",
      "접속기록은 최소 얼마 동안 보관해야 하나요?",
      "개인정보처리시스템 접근권한은 어떻게 관리해야 해?",
    ],
    "인증·제도": [
      "ISMS-P에서 외부 위탁업체 보안 관리 항목은 뭐야?",
      "클라우드 서비스 보안인증(CSAP) 받으려면 어떤 절차를 거쳐?",
      "정보보호 공시는 어떤 회사가 해야 해?",
    ],
    "개발·인프라": [
      "SQL 삽입 같은 보안약점은 어떻게 점검해?",
      "제로트러스트의 핵심 원칙이 뭐야?",
      "암호화할 때 안전한 대칭키 알고리즘은 뭐가 있어?",
    ],
    "사고 대응": [
      "개인정보가 유출되면 정보주체에게 무엇을 알려야 해?",
      "랜섬웨어에 감염됐을 때 처음에 무엇을 해야 하나요?",
    ],
  };

  const $ = (s) => document.querySelector(s);
  const q = $("#q");
  const form = $("#askForm");
  const askBtn = $("#askBtn");
  let busy = false;
  let lastAnswer = "";

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => (t.hidden = true), 2200);
  }

  // ----- 예시 질문 -----
  const tabs = document.querySelector(".cat-tabs");
  const chips = $("#chips");
  function renderChips(cat) {
    tabs.querySelectorAll(".cat").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.cat === cat)));
    chips.innerHTML = EXAMPLES[cat].map((t) => `<button type="button" class="chip">${esc(t)}</button>`).join("");
  }
  tabs.innerHTML = Object.keys(EXAMPLES)
    .map((c) => `<button type="button" class="cat" role="tab" data-cat="${esc(c)}">${esc(c)}</button>`)
    .join("");
  tabs.addEventListener("click", (e) => {
    const b = e.target.closest(".cat");
    if (b) renderChips(b.dataset.cat);
  });
  chips.addEventListener("click", (e) => {
    const b = e.target.closest(".chip");
    if (!b) return;
    q.value = b.textContent;
    autosize();
    ask(q.value);
  });
  renderChips("개인정보");

  // ----- 입력창 -----
  function autosize() {
    q.style.height = "auto";
    q.style.height = Math.min(q.scrollHeight, 180) + "px";
    $("#qLen").textContent = q.value.length;
  }
  q.addEventListener("input", autosize);
  window.addEventListener("resize", autosize);
  q.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    ask(q.value);
  });

  // ----- 진행 표시 -----
  let stepTimer = [];
  function progress(on) {
    const p = $("#progress");
    stepTimer.forEach(clearTimeout);
    stepTimer = [];
    const items = [...p.querySelectorAll("li")];
    items.forEach((li) => li.classList.remove("on", "done"));
    p.hidden = !on;
    if (!on) return;
    const set = (i) => items.forEach((li, j) => { li.classList.toggle("done", j < i); li.classList.toggle("on", j === i); });
    set(0);
    stepTimer.push(setTimeout(() => set(1), 500));
    stepTimer.push(setTimeout(() => set(2), 1700));
  }

  // ----- 답변 렌더링 -----
  function highlight(text, terms) {
    let html = esc(text);
    const ts = (terms || []).filter((t) => t.length >= 2).sort((a, b) => b.length - a.length).slice(0, 8);
    if (!ts.length) return html;
    const re = new RegExp("(" + ts.map((t) => esc(t).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "gi");
    return html.replace(re, "<mark>$1</mark>");
  }

  function renderAnswer(text, n) {
    const lines = String(text).split(/\n+/).map((l) => l.trim()).filter(Boolean);
    let html = "";
    let inList = false;
    lines.forEach((line, i) => {
      const isItem = /^[-•*]\s+/.test(line) || /^\d+[.)]\s+/.test(line);
      let body = esc(line.replace(/^[-•*]\s+/, "").replace(/^\d+[.)]\s+/, "").replace(/\*\*/g, ""));
      body = body.replace(/\[(\d{1,2})\]/g, (m, d) => (+d >= 1 && +d <= n ? `<button type="button" class="cite" data-ref="${d}" aria-label="근거 ${d}번 보기">${d}</button>` : m));
      body = body.replace(/(제\d+조(?:의\d+)?(?:제\d+항)?)/g, '<span class="art">$1</span>');
      if (isItem) {
        if (!inList) { html += "<ul>"; inList = true; }
        html += `<li>${body}</li>`;
      } else {
        if (inList) { html += "</ul>"; inList = false; }
        html += `<p${i === 0 ? ' class="lead"' : ""}>${body}</p>`;
      }
    });
    if (inList) html += "</ul>";
    return html;
  }

  function renderSources(hits, terms) {
    $("#srcList").innerHTML = hits
      .map((h, i) => {
        const law = h.source_priority === "원문";
        const art = h.article_no ? `<span class="art-tag">${esc(h.article_no.slice(0, 40))}</span>` : "";
        const heading = h.article_heading ? `<span>${esc(h.article_heading)}</span>` : "";
        const page = h.page_label ? `${esc(h.page_label)}쪽` : h.page_number != null ? `PDF ${esc(h.page_number)}쪽` : "";
        return `<li class="src" id="src-${i + 1}">
          <div class="src-top">
            <span class="src-no">${i + 1}</span>
            <div class="src-main">
              <div class="src-title">${esc(h.title)}</div>
              <div class="src-sub">
                <span class="badge ${law ? "law" : "guide"}">${law ? "원문" : "해설"}</span>
                ${art}${heading}${page ? `<span>· ${page}</span>` : ""}
              </div>
            </div>
          </div>
          <div class="src-text">${highlight(h.text, terms)}</div>
          <button type="button" class="more" aria-expanded="false">펼쳐 보기</button>
        </li>`;
      })
      .join("");
  }

  document.addEventListener("click", (e) => {
    const c = e.target.closest(".cite");
    if (c) {
      const el = document.getElementById("src-" + c.dataset.ref);
      if (el) {
        el.classList.add("open", "flash");
        el.querySelector(".more").textContent = "접기";
        el.querySelector(".more").setAttribute("aria-expanded", "true");
        el.scrollIntoView({ behavior: "smooth", block: "start" });
        setTimeout(() => el.classList.remove("flash"), 1400);
      }
      return;
    }
    const m = e.target.closest(".more");
    if (m) {
      const li = m.closest(".src");
      const open = li.classList.toggle("open");
      m.textContent = open ? "접기" : "펼쳐 보기";
      m.setAttribute("aria-expanded", String(open));
    }
    if (e.target.closest("[data-close]")) e.target.closest("dialog").close();
  });

  function showEmpty(icon, title, desc) {
    const el = $("#emptyCard");
    el.innerHTML = `<div class="em-ic" aria-hidden="true">${icon}</div><h3>${esc(title)}</h3><p>${esc(desc)}</p><p style="margin-top:14px"><button type="button" class="ghost-btn" id="againBtn2">다른 질문하기</button></p>`;
    el.querySelector("#againBtn2").addEventListener("click", () => $("#againBtn").click());
    el.hidden = false;
  }

  // ----- 질문 보내기 -----
  async function ask(text) {
    const query = String(text || "").trim();
    if (!query) { q.focus(); toast("질문을 입력해 주세요"); return; }
    if (busy) return;
    busy = true;
    askBtn.disabled = true;
    document.body.classList.add("has-result");
    $("#result").hidden = false;
    $("#qEcho").textContent = query;
    ["#answerCard", "#emptyCard", "#sourcesWrap"].forEach((s) => ($(s).hidden = true));
    progress(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
    const started = performance.now();
    try {
      const r = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      const data = await r.json().catch(() => ({}));
      progress(false);
      if (!r.ok) {
        const icon = r.status === 429 ? "⏳" : "⚠️";
        showEmpty(icon, r.status === 429 ? "잠시 쉬어 갈게요" : "답을 가져오지 못했어요", data.message || "잠시 후 다시 시도해 주세요.");
        return;
      }
      if (data.out_of_scope || !data.hits?.length) {
        showEmpty("🔎", "관련 문서를 찾지 못했어요", "정보보호·개인정보보호 규정과 관련된 질문을 해 주세요. 예: 접속기록 보관 기간, ISMS-P 인증 항목");
        return;
      }
      const secs = ((performance.now() - started) / 1000).toFixed(1);
      if (data.answer) {
        lastAnswer = data.answer;
        $("#answerBody").innerHTML = renderAnswer(data.answer, data.hits.length);
        $("#answerMeta").textContent = `${secs}초 · 근거 ${data.hits.length}개 참고`;
        $("#answerCard").hidden = false;
      } else if (data.answer_error) {
        showEmpty("💡", "AI 요약은 잠시 쉬고 있어요", data.answer_error);
      }
      renderSources(data.hits, data.meta?.terms);
      $("#srcMeta").textContent = `관련도 순 ${data.hits.length}개 · 원문 우선`;
      $("#sourcesWrap").hidden = false;
      q.value = ""; /* 답변이 나오면 입력창 비우기 */
      autosize();
      if ($("#qLen")) $("#qLen").textContent = "0";
    } catch {
      progress(false);
      showEmpty("📡", "연결이 불안정해요", "네트워크 상태를 확인한 뒤 다시 시도해 주세요.");
    } finally {
      busy = false;
      askBtn.disabled = false;
    }
  }

  $("#copyBtn").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(lastAnswer.replace(/\[(\d+)\]/g, "[근거$1]"));
      toast("답변을 복사했어요");
    } catch {
      toast("복사하지 못했어요");
    }
  });
  $("#againBtn").addEventListener("click", () => {
    document.body.classList.remove("has-result");
    $("#result").hidden = true;
    q.value = "";
    autosize();
    history.replaceState(null, "", location.pathname);
    window.scrollTo({ top: 0 });
    q.focus();
  });
  $(".brand").addEventListener("click", (e) => {
    e.preventDefault();
    $("#againBtn").click();
  });

  // ----- 문서 목록 -----
  let docsLoaded = false;
  async function loadDocs() {
    if (docsLoaded) return;
    try {
      const r = await fetch("/api/docs");
      const docs = await r.json();
      if (!Array.isArray(docs)) throw new Error();
      docsLoaded = true;
      $("#docCount").textContent = docs.length;
      const groups = [
        ["법령·고시 원문", docs.filter((d) => d.source_priority === "원문" && !d.finance)],
        ["정부 안내서·가이드", docs.filter((d) => d.source_priority !== "원문" && !d.finance)],
        ["금융 분야 (금융 질문일 때만 검색)", docs.filter((d) => d.finance)],
      ];
      $("#docsBody").innerHTML = groups
        .filter(([, list]) => list.length)
        .map(([name, list]) => `<div class="doc-group"><h3>${esc(name)} · ${list.length}종</h3>${list
          .map((d) => `<div class="doc-row"><span class="n">${esc(d.doc_no)}</span><span class="t">${esc(d.title)}</span><span class="c">${esc(d.chunks)}조각</span></div>`)
          .join("")}</div>`)
        .join("");
    } catch {
      $("#docsBody").innerHTML = '<p class="muted">문서 목록을 불러오지 못했어요.</p>';
    }
  }
  $("#openDocs").addEventListener("click", () => { $("#docsDlg").showModal(); loadDocs(); });
  $("#openAbout").addEventListener("click", () => $("#aboutDlg").showModal());
  document.querySelectorAll("dialog").forEach((d) => d.addEventListener("click", (e) => { if (e.target === d) d.close(); }));

  // ----- 주소로 들어온 질문 -----
  const initial = new URLSearchParams(location.search).get("q");
  if (initial) {
    q.value = initial.slice(0, 300);
    autosize();
    ask(q.value);
  }
})();
