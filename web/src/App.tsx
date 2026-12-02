import { useState } from "react";

const EXAMPLES = [
  "개인정보 처리방침에는 어떤 내용이 반드시 들어가야 해?",
  "ISMS-P에서 외부 위탁업체 보안 관리 항목은 뭐야?",
  "제로트러스트의 핵심 원칙이 뭐야?",
  "SQL 삽입 같은 보안약점은 어떻게 점검해?",
];

type Hit = {
  citation: string;
  body_text: string;
  doc_no: string;
  article_no?: string;
};

export default function App() {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [answer, setAnswer] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [error, setError] = useState("");

  async function ask(q: string) {
    const text = q.trim();
    if (!text) return;
    setQuery(text);
    setLoading(true);
    setError("");
    setAnswer("");
    setHits([]);
    try {
      const r = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: text }),
      });
      const data = await r.json();
      if (!r.ok) {
        setError(data.message || "요청에 실패했습니다.");
        return;
      }
      setAnswer(data.answer || "");
      setHits(data.hits || []);
    } catch {
      setError("네트워크 오류가 발생했습니다.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto flex min-h-screen max-w-lg flex-col px-4 py-6 sm:max-w-xl">
        <header className="mb-6 space-y-2">
          <p className="text-sm text-sky-300">정보보호 문서 검색 · 연습용 챗봇</p>
          <h1 className="text-2xl font-semibold leading-snug">궁금한 걸 쉬운 말로 물어보세요</h1>
          <p className="text-sm text-slate-400">
            한국 공식 정보보호·개인정보 문서 40종에서 근거를 찾습니다.
          </p>
        </header>

        <motionExamples onPick={ask} />

        <form
          className="mt-4 space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            ask(query);
          }}
        >
          <label className="block text-sm font-medium text-slate-300" htmlFor="q">
            질문
          </label>
          <textarea
            id="q"
            rows={3}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="예: 개인정보 유출하면 언제까지 신고해야 해?"
            className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-base text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-sky-600 py-3 text-base font-medium text-white disabled:opacity-50"
          >
            {loading ? "검색 중…" : "검색하고 답변 받기"}
          </button>
        </form>

        {error && (
          <p className="mt-4 rounded-lg border border-amber-500/40 bg-amber-950/40 px-3 py-2 text-sm text-amber-100">
            {error}
          </p>
        )}

        {answer && (
          <section className="mt-6 rounded-xl border border-slate-800 bg-slate-900 p-4">
            <h2 className="mb-2 text-sm font-semibold text-sky-300">답변</h2>
            <p className="whitespace-pre-wrap text-sm leading-relaxed">{answer}</p>
          </section>
        )}

        {hits.length > 0 && (
          <section className="mt-4 space-y-3 pb-8">
            <h2 className="text-sm font-semibold text-slate-300">근거</h2>
            {hits.map((h, i) => (
              <details
                key={`${h.citation}-${i}`}
                className="rounded-xl border border-slate-800 bg-slate-900/80 p-3"
                open={i === 0}
              >
                <summary className="cursor-pointer text-sm font-medium text-sky-200">
                  {h.citation}
                </summary>
                <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-slate-300">
                  {h.body_text}
                </p>
              </details>
            ))}
          </section>
        )}

        <footer className="mt-auto border-t border-slate-800 pt-4 text-center text-xs text-slate-500">
          법률 자문이 아닙니다 · 교육·연습용입니다. 중요한 결정은 원문과 전문가 확인을 권장합니다.
        </footer>
      </div>
    </div>
  );
}

function motionExamples({ onPick }: { onPick: (q: string) => void }) {
  return (
    <div className="space-y-2">
      <p className="text-xs text-slate-500">예시 질문</p>
      <div className="flex flex-wrap gap-2">
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            type="button"
            onClick={() => onPick(ex)}
            className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1.5 text-left text-xs text-slate-200 hover:border-sky-600"
            style={{ maxWidth: "390px" }}
          >
            {ex}
          </button>
        ))}
      </div>
    </div>
  );
}