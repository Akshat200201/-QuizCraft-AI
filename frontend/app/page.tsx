import { Suspense } from "react";

import { StatusBadge } from "@/components/status-badge";
import { ThemeToggle } from "@/components/theme";
import { ButtonLink } from "@/components/ui/button";
import { getBackendStatus } from "@/lib/server/backend-status";

async function SystemStatus() {
  const status = await getBackendStatus();
  return (
    <>
      <StatusBadge label="API" state={status.api} />
      <StatusBadge label="Database" state={status.database} />
    </>
  );
}

const FEATURES = [
  {
    title: "From a topic or a document",
    body: "Type a topic or upload a PDF, DOCX or TXT file. Document questions cite where their answer comes from.",
  },
  {
    title: "Technical and non-technical",
    body: "Code reading, output prediction and debugging for developers; scenarios and comprehension for everyone else.",
  },
  {
    title: "Review before you use it",
    body: "AI makes mistakes. Edit, delete or regenerate any question before publishing.",
  },
  {
    title: "Learn from results",
    body: "Objective questions are graded instantly with explanations and a breakdown by difficulty and type.",
  },
];

export default function HomePage() {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col px-6 py-10 sm:py-16">
      <div className="mb-10 flex items-center justify-between">
        <p className="flex items-center gap-2 text-sm font-semibold text-indigo-700">
          <span
            aria-hidden="true"
            className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white shadow-sm"
          >
            Q
          </span>
          QuizCraft AI
        </p>
        <ThemeToggle />
      </div>
      <h1 className="animate-fade-in-up mt-2 text-4xl font-semibold tracking-tight text-zinc-900 sm:text-5xl">
        Turn any topic or document into a quiz.
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-zinc-600">
        Generate, review and take quizzes at the difficulty you choose — then see exactly where to
        improve.
      </p>
      <div className="mt-8 flex flex-wrap gap-3">
        <ButtonLink href="/register" size="lg">
          Create a free account
        </ButtonLink>
        <ButtonLink href="/login" size="lg" variant="secondary">
          Sign in
        </ButtonLink>
      </div>

      <ul className="mt-14 grid gap-4 sm:grid-cols-2">
        {FEATURES.map((f, i) => (
          <li
            key={f.title}
            style={{ animationDelay: `${120 + i * 70}ms` }}
            className="animate-fade-in-up rounded-xl border border-zinc-200 bg-surface p-5 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md"
          >
            <h2 className="font-semibold text-zinc-900">{f.title}</h2>
            <p className="mt-1 text-sm text-zinc-600">{f.body}</p>
          </li>
        ))}
      </ul>

      <section
        aria-labelledby="system-status-heading"
        className="mt-14 max-w-sm rounded-xl border border-zinc-200 bg-surface px-5 py-2"
      >
        <h2
          id="system-status-heading"
          className="pt-2 text-xs font-semibold uppercase text-zinc-500"
        >
          System status
        </h2>
        <div className="divide-y divide-zinc-100" aria-live="polite">
          <Suspense
            fallback={
              <>
                <StatusBadge label="API" state="checking" />
                <StatusBadge label="Database" state="checking" />
              </>
            }
          >
            <SystemStatus />
          </Suspense>
        </div>
      </section>
    </main>
  );
}
