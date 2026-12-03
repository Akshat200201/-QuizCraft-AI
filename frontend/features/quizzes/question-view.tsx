import type { ReactNode } from "react";

import { CodeBlock } from "@/components/code-block";
import { Badge } from "@/components/ui/feedback";
import type {
  Difficulty,
  OptionOut,
  QuestionType,
  SourceReference,
  Variant,
} from "@/lib/api/types";
import {
  DIFFICULTY_LABELS,
  DIFFICULTY_TONES,
  QUESTION_TYPE_SHORT,
  VARIANT_LABELS,
} from "@/lib/labels";
import { cn } from "@/lib/utils";

export function QuestionMeta({
  type,
  difficulty,
  variant,
  marks,
  children,
}: {
  type: QuestionType;
  difficulty: Difficulty;
  variant: Variant;
  marks: number;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <Badge tone={DIFFICULTY_TONES[difficulty]}>{DIFFICULTY_LABELS[difficulty]}</Badge>
      <Badge>{QUESTION_TYPE_SHORT[type]}</Badge>
      {variant !== "standard" && <Badge tone="indigo">{VARIANT_LABELS[variant]}</Badge>}
      <span className="text-xs text-zinc-500">
        {marks} {marks === 1 ? "mark" : "marks"}
      </span>
      {children}
    </div>
  );
}

export function QuestionStem({
  prompt,
  context,
  codeSnippet,
  codeLanguage,
  headingId,
}: {
  prompt: string;
  context: string | null;
  codeSnippet: string | null;
  codeLanguage: string | null;
  headingId?: string;
}) {
  return (
    <div className="space-y-3">
      {context && (
        <p className="rounded-lg bg-zinc-50 p-3 text-sm whitespace-pre-line text-zinc-700">
          {context}
        </p>
      )}
      <p id={headingId} className="font-medium whitespace-pre-line text-zinc-900">
        {prompt}
      </p>
      {codeSnippet && <CodeBlock code={codeSnippet} language={codeLanguage} />}
    </div>
  );
}

/** Option list with correct / chosen markers (text + icon, not colour alone). */
export function OptionList({
  options,
  correctIds,
  chosenIds = [],
}: {
  options: OptionOut[];
  correctIds: string[];
  chosenIds?: string[];
}) {
  return (
    <ul className="space-y-1.5">
      {options.map((option, index) => {
        const correct = correctIds.includes(option.id);
        const chosen = chosenIds.includes(option.id);
        return (
          <li
            key={option.id}
            className={cn(
              "flex gap-2 rounded-lg border px-3 py-2 text-sm",
              correct
                ? "border-emerald-300 bg-emerald-50"
                : chosen
                  ? "border-red-300 bg-red-50"
                  : "border-zinc-200",
            )}
          >
            <span className="font-medium text-zinc-500">{String.fromCharCode(65 + index)}.</span>
            <span className="flex-1 text-zinc-900">{option.text}</span>
            {correct && <span className="text-xs font-semibold text-emerald-700">✓ Correct</span>}
            {chosen && (
              <span
                className={cn(
                  "text-xs font-semibold",
                  correct ? "text-emerald-700" : "text-red-700",
                )}
              >
                Your answer
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function SourceRef({ reference }: { reference: SourceReference | null }) {
  if (!reference) return null;
  if (reference.status !== "verified") {
    return (
      <p className="text-xs text-zinc-500">
        Source reference unavailable — we couldn&apos;t verify a supporting passage in the document.
      </p>
    );
  }
  const where = [
    reference.page ? `page ${reference.page}` : null,
    reference.heading ? `“${reference.heading}”` : null,
  ]
    .filter(Boolean)
    .join(", ");
  return (
    <blockquote className="border-l-2 border-indigo-300 pl-3 text-xs text-zinc-600">
      <span className="font-medium text-zinc-700">Source{where ? ` (${where})` : ""}:</span>{" "}
      {reference.excerpt}
    </blockquote>
  );
}
