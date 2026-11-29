const missingPdfs = [
  {
    name: "05_가이드_인공지능_AI_보안_안내서.pdf",
    href: "https://drive.google.com/file/d/18GwewT5KAq_8SluPns0tUe-FPAmRVSRZ/view",
  },
  {
    name: "06_가이드_개인정보_처리방침_작성지침.pdf",
    href: "https://drive.google.com/file/d/1sKCS1sl0g0g3Onebl_JKc7021IX3eGYc/view",
  },
  {
    name: "13_가이드_가명정보_처리_가이드라인_2026.pdf",
    href: "https://drive.google.com/file/d/1aqL2WNYIFDVk3P9P-wXvlqJuXANmIT2t/view",
  },
  {
    name: "15_안내서_개인정보_유출등_대응_안내서_2026.pdf",
    href: "https://drive.google.com/file/d/18sYqezHPyBM8M6o9wQrs_cbml-j0FjYH/view",
  },
  {
    name: "23_가이드_SW_공급망_보안_가이드라인_1.0_전체본_2024.pdf",
    href: "https://drive.google.com/file/d/13Mn7_sMeB4jKWXuJOeSeSczbONqKD9pR/view",
  },
  {
    name: "28_안내서_홈페이지_개인정보_노출방지_2024.pdf",
    href: "https://drive.google.com/file/d/1mEGN8_CXTIYwfFIxdC4ZbiHx6eSWjEww/view",
  },
  {
    name: "33_가이드_소프트웨어_보안약점_진단가이드_2021.pdf",
    href: "https://drive.google.com/file/d/1MiTTIZ-kJKwoTQSFbzscNlESNj4shA7R/view",
  },
];

const phases = [
  {
    id: "Phase 0",
    title: "준비",
    status: "blocked" as const,
    detail: "PDF 33/40 수신. MCP 다운로드 10MB 상한.",
  },
  {
    id: "Phase 1",
    title: "문서 레지스트리",
    status: "pending" as const,
    detail: "Phase 0 통과 후 시작",
  },
  {
    id: "Phase 2",
    title: "텍스트 추출·OCR",
    status: "pending" as const,
    detail: "Tesseract kor + PyMuPDF",
  },
  {
    id: "Phase 3",
    title: "청킹",
    status: "pending" as const,
    detail: "법령·체크리스트·안내서 규칙",
  },
  {
    id: "Phase 4",
    title: "임베딩·인덱스",
    status: "pending" as const,
    detail: "BAAI/bge-m3, ChromaDB, BM25",
  },
  {
    id: "Phase 5",
    title: "검색·검증",
    status: "pending" as const,
    detail: "하이브리드 RRF, 검증 6문항",
  },
];

function StatusBadge({
  status,
}: {
  status: "ok" | "blocked" | "pending";
}) {
  const label =
    status === "ok" ? "통과" : status === "blocked" ? "대기" : "예정";
  const cls =
    status === "ok"
      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
      : status === "blocked"
        ? "bg-amber-500/20 text-amber-200 border-amber-500/40"
        : "bg-slate-500/20 text-slate-300 border-slate-600/40";
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {label}
    </span>
  );
}

export default function App() {
  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-800 bg-ink-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-5xl flex-col gap-2 px-4 py-8 sm:px-6">
          <p className="text-sm font-medium text-accent-soft">
            정보보호 공식 문서 RAG
          </p>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            구축 진행 현황
          </h1>
          <p className="max-w-2xl text-sm text-slate-400">
            한국 정보보호·금융 규제 PDF 40종을 로컬에서 색인하는 프로젝트입니다.
            규칙 정본은 가이드 v2, 실행 순서는 구축 계획서를 따릅니다. 유료 API는
            사용하지 않습니다.
          </p>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-8 px-4 py-8 sm:px-6">
        <section className="grid gap-4 sm:grid-cols-3">
          <article className="rounded-xl border border-slate-800 bg-ink-900 p-5">
            <p className="text-xs uppercase tracking-wide text-slate-500">
              현재 단계
            </p>
            <p className="mt-2 text-xl font-semibold">Phase 0</p>
            <p className="mt-1 text-sm text-amber-200">미통과 — PDF 7개 부족</p>
          </article>
          <article className="rounded-xl border border-slate-800 bg-ink-900 p-5">
            <p className="text-xs uppercase tracking-wide text-slate-500">
              수신 PDF
            </p>
            <p className="mt-2 text-xl font-semibold">33 / 40</p>
            <p className="mt-1 text-sm text-slate-400">열림 검증 완료</p>
          </article>
          <article className="rounded-xl border border-slate-800 bg-ink-900 p-5">
            <p className="text-xs uppercase tracking-wide text-slate-500">
              스택 (계획)
            </p>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              PyMuPDF · ChromaDB · bge-m3 · Kiwi BM25 · Tesseract
            </p>
          </article>
        </section>

        <section>
          <h2 className="mb-4 text-lg font-semibold">단계별 로드맵</h2>
          <ul className="space-y-3">
            {phases.map((p) => (
              <li
                key={p.id}
                className="flex flex-col gap-2 rounded-xl border border-slate-800 bg-ink-900 p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <p className="font-medium">
                    {p.id} — {p.title}
                  </p>
                  <p className="text-sm text-slate-400">{p.detail}</p>
                </div>
                <StatusBadge
                  status={p.status === "blocked" ? "blocked" : "pending"}
                />
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h2 className="mb-2 text-lg font-semibold">미수신 PDF (7개)</h2>
          <p className="mb-4 text-sm text-slate-400">
            구글 드라이브 MCP 응답 상한 10MB로 자동 수신이 불가합니다. 동일
            파일명으로 <code className="text-slate-300">data/pdf/</code>에 넣으면
            Phase 0을 다시 검증합니다.
          </p>
          <ul className="divide-y divide-slate-800 overflow-hidden rounded-xl border border-slate-800 bg-ink-900">
            {missingPdfs.map((f) => (
              <li key={f.name} className="px-4 py-3">
                <a
                  href={f.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-accent-soft underline decoration-accent/40 underline-offset-2 hover:text-white"
                >
                  {f.name}
                </a>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-xl border border-slate-800 bg-gradient-to-br from-ink-900 to-ink-950 p-5 text-sm text-slate-400">
          <p>
            검색 UI는 Phase 5 이후 CLI(
            <code className="text-slate-300">python -m src.search</code>)로
            먼저 제공됩니다. 이 페이지는 게시·공유용 진행 현황판입니다.
          </p>
        </section>
      </main>
    </div>
  );
}