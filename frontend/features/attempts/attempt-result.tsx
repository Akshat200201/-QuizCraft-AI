"use client";

import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { ScoreRing } from "@/components/score-ring";
import { Button, ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Card, PageHeader } from "@/components/ui/feedback";
import { ListSkeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { attemptApi, useAttemptResult } from "@/features/quizzes/api";
import {
  OptionList,
  QuestionMeta,
  QuestionStem,
  SourceRef,
} from "@/features/quizzes/question-view";
import { errorMessage } from "@/lib/api/client";
import type { BreakdownRow, QuestionOutcome } from "@/lib/api/types";
import {
  ATTEMPT_STATUS,
  DIFFICULTY_LABELS,
  OUTCOME,
  QUESTION_TYPE_SHORT,
  formatPercent,
} from "@/lib/labels";
import { cn, formatDateTime } from "@/lib/utils";

const FILTERS: Array<{ id: "all" | QuestionOutcome; label: string }> = [
  { id: "all", label: "All" },
  { id: "incorrect", label: "Incorrect" },
  { id: "unanswered", label: "Unanswered" },
  { id: "pending_review", label: "Needs review" },
  { id: "correct", label: "Correct" },
];

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card className="p-4 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md">
      <p className="text-sm text-zinc-600">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-zinc-900">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-zinc-500">{hint}</p>}
    </Card>
  );
}

function BreakdownTable({
  caption,
  rows,
  label,
}: {
  caption: string;
  rows: BreakdownRow[];
  label: (key: string) => string;
}) {
  return (
    <Card className="overflow-x-auto">
      <table className="w-full text-sm">
        <caption className="px-4 pt-4 text-left font-semibold text-zinc-900">{caption}</caption>
        <thead>
          <tr className="text-left text-xs text-zinc-500">
            <th scope="col" className="px-4 py-2 font-medium">
              Group
            </th>
            <th scope="col" className="px-2 py-2 font-medium">
              Correct
            </th>
            <th scope="col" className="px-2 py-2 font-medium">
              Unanswered
            </th>
            <th scope="col" className="px-2 py-2 font-medium">
              Review
            </th>
            <th scope="col" className="px-4 py-2 text-right font-medium">
              Score
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100">
          {rows.map((row) => (
            <tr key={row.key} className="transition-colors hover:bg-zinc-50">
              <th scope="row" className="px-4 py-2 text-left font-medium text-zinc-900">
                {label(row.key)}
              </th>
              <td className="px-2 py-2">
                {row.correct}/{row.total}
              </td>
              <td className="px-2 py-2">{row.unanswered}</td>
              <td className="px-2 py-2">{row.pending_review}</td>
              <td className="px-4 py-2 text-right">{formatPercent(row.percentage)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

export function AttemptResultView() {
  const { attemptId } = useParams<{ attemptId: string }>();
  const router = useRouter();
  const { data: result, error, isPending } = useAttemptResult(attemptId);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]["id"]>("all");
  const [retaking, setRetaking] = useState(false);
  const toast = useToast();

  if (isPending) return <ListSkeleton rows={4} label="Loading results" />;
  if (error || !result) {
    return (
      <Alert
        tone="error"
        title="We couldn't load these results"
        action={<ButtonLink href="/history">Back to history</ButtonLink>}
      >
        {errorMessage(error)}
      </Alert>
    );
  }

  async function retake() {
    setRetaking(true);
    try {
      const attempt = await attemptApi.start(result!.quiz_id);
      router.push(`/attempts/${attempt.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
      setRetaking(false);
    }
  }

  const shown = result.questions.filter((q) => filter === "all" || q.outcome === filter);
  const autoGraded = result.max_score !== null && result.max_score > 0;

  return (
    <>
      <PageHeader
        title={result.quiz_title}
        description={`Submitted ${result.submitted_at ? formatDateTime(result.submitted_at) : ""}`}
        actions={
          <>
            <Button onClick={retake} loading={retaking}>
              Retake quiz
            </Button>
            <ButtonLink variant="secondary" href={`/quizzes/${result.quiz_id}`}>
              View quiz
            </ButtonLink>
          </>
        }
      />
      {result.status === "needs_review" && (
        <Alert tone="warning" className="mb-4" title="Some answers need your review">
          {result.pending_review_count} short answer
          {result.pending_review_count === 1 ? " isn't" : "s aren't"} scored automatically. Your
          score covers only the auto-graded questions — compare your written answers with the model
          answers below.
        </Alert>
      )}

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="animate-pop flex items-center gap-4 p-4">
          <ScoreRing percentage={autoGraded ? result.percentage : null} />
          <div>
            <p className="text-sm text-zinc-600">Score</p>
            <p className="mt-0.5 text-xs text-zinc-500">
              {autoGraded
                ? `${result.score} of ${result.max_score} marks`
                : "No auto-graded questions"}
            </p>
          </div>
        </Card>
        <Stat
          label="Correct"
          value={`${result.correct_count}`}
          hint={`Incorrect: ${result.incorrect_count}`}
        />
        <Stat label="Unanswered" value={`${result.unanswered_count}`} />
        <Stat
          label="Status"
          value={ATTEMPT_STATUS[result.status].label}
          hint={
            result.pending_review_count
              ? `${result.pending_review_count} pending review`
              : undefined
          }
        />
      </div>

      <div className="mb-8 grid gap-4 lg:grid-cols-2">
        <BreakdownTable
          caption="By difficulty"
          rows={result.by_difficulty}
          label={(k) => DIFFICULTY_LABELS[k as keyof typeof DIFFICULTY_LABELS] ?? k}
        />
        <BreakdownTable
          caption="By question type"
          rows={result.by_type}
          label={(k) => QUESTION_TYPE_SHORT[k as keyof typeof QUESTION_TYPE_SHORT] ?? k}
        />
      </div>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-zinc-900">Answers and explanations</h2>
        <div role="group" aria-label="Filter questions" className="flex flex-wrap gap-1">
          {FILTERS.map((f) => (
            <Button
              key={f.id}
              size="sm"
              variant={filter === f.id ? "primary" : "secondary"}
              aria-pressed={filter === f.id}
              onClick={() => setFilter(f.id)}
            >
              {f.label}
            </Button>
          ))}
        </div>
      </div>

      {shown.length === 0 ? (
        <p className="text-sm text-zinc-600">No questions in this group.</p>
      ) : (
        <ol className="space-y-4">
          {shown.map((q, index) => {
            const outcome = OUTCOME[q.outcome];
            const headingId = `r-${q.id}`;
            return (
              <li
                key={q.id}
                className="animate-fade-in-up"
                style={{ animationDelay: `${Math.min(index, 8) * 40}ms` }}
              >
                <Card
                  className={cn(
                    "border-l-4 p-5 transition-shadow duration-200 hover:shadow-md",
                    {
                      correct: "border-l-emerald-500",
                      incorrect: "border-l-red-500",
                      unanswered: "border-l-zinc-300",
                      pending_review: "border-l-amber-500",
                    }[q.outcome],
                  )}
                >
                  <article aria-labelledby={headingId} className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <QuestionMeta
                        type={q.question_type}
                        difficulty={q.difficulty}
                        variant={q.variant}
                        marks={q.marks}
                      >
                        <span className="text-xs font-medium text-zinc-500">Q{q.position}</span>
                      </QuestionMeta>
                      <Badge tone={outcome.tone}>
                        <span aria-hidden="true" className="mr-1">
                          {outcome.icon}
                        </span>
                        {outcome.label}
                        {q.marks_awarded !== null && ` · ${q.marks_awarded}/${q.marks}`}
                      </Badge>
                    </div>
                    <QuestionStem
                      headingId={headingId}
                      prompt={q.prompt}
                      context={q.context}
                      codeSnippet={q.code_snippet}
                      codeLanguage={q.code_language}
                    />
                    {q.options.length > 0 && (
                      <OptionList
                        options={q.options}
                        correctIds={q.correct_option_ids}
                        chosenIds={q.your_answer?.option_ids ?? []}
                      />
                    )}
                    {q.question_type === "true_false" && (
                      <p className="text-sm">
                        Your answer:{" "}
                        <strong>
                          {typeof q.your_answer?.value === "boolean"
                            ? q.your_answer.value
                              ? "True"
                              : "False"
                            : "—"}
                        </strong>
                        {" · "}Correct answer:{" "}
                        <strong className="text-emerald-700">
                          {q.correct_boolean ? "True" : "False"}
                        </strong>
                      </p>
                    )}
                    {q.question_type === "short_answer" && (
                      <div className="grid gap-3 text-sm sm:grid-cols-2">
                        <div>
                          <p className="font-medium text-zinc-900">Your answer</p>
                          <p className="mt-1 whitespace-pre-line text-zinc-700">
                            {q.your_answer?.text ?? "—"}
                          </p>
                        </div>
                        <div>
                          <p className="font-medium text-zinc-900">Model answer</p>
                          <p className="mt-1 whitespace-pre-line text-zinc-700">{q.model_answer}</p>
                          {q.rubric.length > 0 && (
                            <ul className="mt-2 list-disc pl-5 text-zinc-600">
                              {q.rubric.map((r) => (
                                <li key={r}>{r}</li>
                              ))}
                            </ul>
                          )}
                        </div>
                      </div>
                    )}
                    {q.explanation && (
                      <p className="text-sm text-zinc-700">
                        <span className="font-medium text-zinc-900">Explanation:</span>{" "}
                        {q.explanation}
                      </p>
                    )}
                    <SourceRef reference={q.source_reference} />
                  </article>
                </Card>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}
