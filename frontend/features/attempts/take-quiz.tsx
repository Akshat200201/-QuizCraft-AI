"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Button, ButtonLink } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Alert, Card } from "@/components/ui/feedback";
import { Textarea } from "@/components/ui/form";
import { ListSkeleton } from "@/components/ui/skeleton";
import { PageLoader, Spinner } from "@/components/ui/spinner";
import { isAnswered, toPayload } from "@/features/attempts/answer-utils";
import { attemptApi, useAttempt, useSubmitAttempt } from "@/features/quizzes/api";
import { QuestionMeta, QuestionStem } from "@/features/quizzes/question-view";
import { errorMessage } from "@/lib/api/client";
import type { Answer, TakingQuestion } from "@/lib/api/types";
import { cn } from "@/lib/utils";

type SaveState = "idle" | "saving" | "saved" | "error";

export function TakeQuiz() {
  const { attemptId } = useParams<{ attemptId: string }>();
  const router = useRouter();
  const { data: attempt, error, isPending } = useAttempt(attemptId);
  const submit = useSubmitAttempt(attemptId);
  const [answers, setAnswers] = useState<Record<string, Answer>>({});
  const [index, setIndex] = useState(0);
  // Direction of the last move, so the question card slides in from the matching side.
  const [direction, setDirection] = useState<"forward" | "back">("forward");
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const timers = useRef<Record<string, ReturnType<typeof setTimeout>>>({});
  const inFlight = useRef<Set<Promise<unknown>>>(new Set());
  const chains = useRef<Record<string, Promise<void>>>({});
  const loaded = useRef(false);

  useEffect(() => {
    if (attempt && !loaded.current) {
      loaded.current = true;
      setAnswers(attempt.answers);
      if (attempt.status !== "in_progress") router.replace(`/attempts/${attempt.id}/result`);
    }
  }, [attempt, router]);

  useEffect(() => {
    const pending = timers.current;
    return () => Object.values(pending).forEach(clearTimeout);
  }, []);

  function persist(question: TakingQuestion, answer: Answer) {
    setSaveState("saving");
    setSaveError(null);
    // Chain saves per question so an older request can never overwrite a newer answer.
    const previous = chains.current[question.id] ?? Promise.resolve();
    const request: Promise<void> = previous
      .then(() =>
        attemptApi.saveAnswer(attemptId, question.id, toPayload(question.question_type, answer)),
      )
      .then(() => setSaveState("saved"))
      .catch((err: unknown) => {
        setSaveState("error");
        setSaveError(errorMessage(err));
      })
      .finally(() => inFlight.current.delete(request));
    chains.current[question.id] = request;
    inFlight.current.add(request);
  }

  function update(question: TakingQuestion, answer: Answer, debounceMs = 0) {
    setAnswers((prev) => ({ ...prev, [question.id]: answer }));
    clearTimeout(timers.current[question.id]);
    if (debounceMs) {
      setSaveState("saving");
      timers.current[question.id] = setTimeout(() => persist(question, answer), debounceMs);
    } else {
      persist(question, answer);
    }
  }

  function goTo(next: number) {
    if (!attempt) return;
    const clamped = Math.max(0, Math.min(attempt.questions.length - 1, next));
    if (clamped === index) return;
    setDirection(clamped > index ? "forward" : "back");
    setIndex(clamped);
  }

  // Keyboard shortcuts: ←/→ move between questions; 1–9 or A–I pick an option;
  // T/F answer true/false. Ignored while typing, with modifiers, or when a dialog is open.
  useEffect(() => {
    if (!attempt || attempt.status !== "in_progress" || confirming) return;
    const current = attempt.questions[index];
    function onKeyDown(event: KeyboardEvent) {
      if (event.altKey || event.ctrlKey || event.metaKey || event.defaultPrevented) return;
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName;
      const inputType = (target as HTMLInputElement | null)?.type;
      const typing =
        tag === "TEXTAREA" ||
        tag === "SELECT" ||
        target?.isContentEditable ||
        (tag === "INPUT" && inputType !== "radio" && inputType !== "checkbox");
      if (typing) return;
      // Radios use arrow keys natively to move between options; leave that alone.
      const onRadio = tag === "INPUT" && inputType === "radio";
      const key = event.key.toLowerCase();
      if (key === "arrowright" && !onRadio) {
        event.preventDefault();
        goTo(index + 1);
        return;
      }
      if (key === "arrowleft" && !onRadio) {
        event.preventDefault();
        goTo(index - 1);
        return;
      }
      const type = current.question_type;
      if (type === "true_false" && (key === "t" || key === "f")) {
        event.preventDefault();
        update(current, { value: key === "t" });
        return;
      }
      if (type === "single_choice" || type === "multiple_select") {
        let n = -1;
        if (/^[1-9]$/.test(key)) n = Number(key) - 1;
        else if (/^[a-i]$/.test(key)) n = key.charCodeAt(0) - 97;
        const option = current.options[n];
        if (!option) return;
        event.preventDefault();
        const selected = answers[current.id]?.option_ids ?? [];
        update(current, {
          option_ids:
            type === "multiple_select"
              ? selected.includes(option.id)
                ? selected.filter((id) => id !== option.id)
                : [...selected, option.id]
              : [option.id],
        });
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  async function flush() {
    // Send any debounced text answers immediately, then wait for all saves.
    if (!attempt) return;
    for (const [qid, timer] of Object.entries(timers.current)) {
      clearTimeout(timer);
      delete timers.current[qid];
      const question = attempt.questions.find((q) => q.id === qid);
      if (question && answers[qid]) persist(question, answers[qid]);
    }
    await Promise.all([...inFlight.current]);
  }

  async function finish() {
    await flush();
    submit.mutate(undefined, {
      onSuccess: () => router.push(`/attempts/${attemptId}/result`),
    });
  }

  if (isPending) return <ListSkeleton rows={4} label="Loading quiz" />;
  if (error || !attempt) {
    return (
      <Alert
        tone="error"
        title="We couldn't load this attempt"
        action={<ButtonLink href="/quizzes">Back to quizzes</ButtonLink>}
      >
        {errorMessage(error)}
      </Alert>
    );
  }
  if (attempt.status !== "in_progress") return <PageLoader label="Loading results…" />;

  const questions = attempt.questions;
  const question = questions[index];
  const answer = answers[question.id] ?? {};
  const answeredCount = questions.filter((q) => isAnswered(q.question_type, answers[q.id])).length;
  const unanswered = questions.length - answeredCount;
  const headingId = `question-${question.id}`;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900">
          {attempt.quiz_title}
        </h1>
        {attempt.quiz_description && (
          <p className="mt-1 text-sm text-zinc-600">{attempt.quiz_description}</p>
        )}
        <div className="mt-4 flex items-center gap-3">
          <div
            className="h-2 flex-1 overflow-hidden rounded-full bg-zinc-200"
            role="progressbar"
            aria-label="Questions answered"
            aria-valuemin={0}
            aria-valuemax={questions.length}
            aria-valuenow={answeredCount}
          >
            <div
              className="h-full rounded-full bg-indigo-600 transition-all duration-500 ease-out"
              style={{ width: `${(answeredCount / questions.length) * 100}%` }}
            />
          </div>
          <span className="text-sm text-zinc-600">
            {answeredCount}/{questions.length} answered
          </span>
        </div>
      </div>

      <nav aria-label="Questions">
        <ol className="flex flex-wrap gap-1.5">
          {questions.map((q, i) => {
            const done = isAnswered(q.question_type, answers[q.id]);
            return (
              <li key={q.id}>
                <button
                  type="button"
                  onClick={() => goTo(i)}
                  aria-current={i === index ? "step" : undefined}
                  aria-label={`Question ${i + 1}, ${done ? "answered" : "not answered"}`}
                  className={cn(
                    "h-9 w-9 rounded-lg text-sm font-medium ring-1 ring-inset transition-all duration-150 hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600",
                    i === index
                      ? "scale-105 bg-indigo-600 text-white shadow-md ring-indigo-600"
                      : done
                        ? "bg-indigo-50 text-indigo-800 ring-indigo-200"
                        : "bg-surface text-zinc-700 ring-zinc-300 hover:ring-indigo-400",
                  )}
                >
                  {i + 1}
                </button>
              </li>
            );
          })}
        </ol>
      </nav>

      <Card
        key={question.id}
        className={cn(
          "overflow-hidden p-6",
          direction === "forward" ? "animate-slide-in-right" : "animate-slide-in-left",
        )}
      >
        <section aria-labelledby={headingId} className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-medium text-zinc-500">
              Question {index + 1} of {questions.length}
            </p>
            <QuestionMeta
              type={question.question_type}
              difficulty={question.difficulty}
              variant={question.variant}
              marks={question.marks}
            />
          </div>
          <QuestionStem
            headingId={headingId}
            prompt={question.prompt}
            context={question.context}
            codeSnippet={question.code_snippet}
            codeLanguage={question.code_language}
          />
          <AnswerInput
            question={question}
            answer={answer}
            labelledBy={headingId}
            onChange={(next, debounce) => update(question, next, debounce)}
          />
        </section>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button variant="secondary" disabled={index === 0} onClick={() => goTo(index - 1)}>
          <span aria-hidden="true">←</span> Previous
        </Button>
        <span className="text-sm" aria-live="polite">
          {saveState === "saving" && <Spinner size="sm" label="Saving…" />}
          {saveState === "saved" && (
            <span className="animate-fade-in text-emerald-700">✓ Saved</span>
          )}
          {saveState === "error" && <span className="text-red-700">Not saved: {saveError}</span>}
        </span>
        {index < questions.length - 1 ? (
          <Button onClick={() => goTo(index + 1)}>
            Next <span aria-hidden="true">→</span>
          </Button>
        ) : (
          <Button onClick={() => setConfirming(true)}>Finish quiz</Button>
        )}
      </div>
      {index < questions.length - 1 && (
        <div className="text-right">
          <Button variant="ghost" size="sm" onClick={() => setConfirming(true)}>
            Submit now
          </Button>
        </div>
      )}
      {submit.error && <Alert tone="error">{errorMessage(submit.error)}</Alert>}
      <ShortcutHint type={question.question_type} optionCount={question.options.length} />

      <ConfirmDialog
        open={confirming}
        title="Submit your answers?"
        confirmLabel="Submit"
        loading={submit.isPending}
        onCancel={() => setConfirming(false)}
        onConfirm={() => void finish()}
      >
        {unanswered > 0
          ? `You have ${unanswered} unanswered question${unanswered === 1 ? "" : "s"}. They will be marked as unanswered.`
          : "You've answered every question."}{" "}
        You can&apos;t change answers after submitting.
      </ConfirmDialog>
    </div>
  );
}

function AnswerInput({
  question,
  answer,
  labelledBy,
  onChange,
}: {
  question: TakingQuestion;
  answer: Answer;
  labelledBy: string;
  onChange: (answer: Answer, debounceMs?: number) => void;
}) {
  const type = question.question_type;
  if (type === "single_choice" || type === "multiple_select") {
    const multi = type === "multiple_select";
    const selected = answer.option_ids ?? [];
    return (
      <fieldset aria-labelledby={labelledBy} className="space-y-2">
        {multi && <p className="text-sm text-zinc-600">Select all that apply.</p>}
        {question.options.map((option, i) => {
          const checked = selected.includes(option.id);
          return (
            <label
              key={option.id}
              className={cn(
                "flex cursor-pointer gap-3 rounded-lg border p-3 text-sm transition-all duration-150",
                "focus-within:ring-2 focus-within:ring-indigo-200 active:scale-[0.99]",
                checked
                  ? "border-indigo-500 bg-indigo-50 shadow-sm"
                  : "border-zinc-200 hover:border-indigo-300 hover:bg-zinc-50",
              )}
            >
              <input
                type={multi ? "checkbox" : "radio"}
                name={`answer-${question.id}`}
                className="mt-0.5 h-4 w-4 accent-indigo-600"
                checked={checked}
                onChange={() =>
                  onChange({
                    option_ids: multi
                      ? checked
                        ? selected.filter((id) => id !== option.id)
                        : [...selected, option.id]
                      : [option.id],
                  })
                }
              />
              <span>
                <span className="mr-1 font-medium text-zinc-500">
                  {String.fromCharCode(65 + i)}.
                </span>
                {option.text}
              </span>
            </label>
          );
        })}
        {selected.length > 0 && (
          <button
            type="button"
            className="text-xs text-zinc-500 underline"
            onClick={() => onChange({ option_ids: [] })}
          >
            Clear answer
          </button>
        )}
      </fieldset>
    );
  }
  if (type === "true_false") {
    return (
      <fieldset aria-labelledby={labelledBy} className="flex gap-3">
        {[true, false].map((value) => (
          <label
            key={String(value)}
            className={cn(
              "flex flex-1 cursor-pointer items-center justify-center gap-2 rounded-lg border p-3 text-sm font-medium transition-all duration-150",
              "focus-within:ring-2 focus-within:ring-indigo-200 active:scale-[0.98]",
              answer.value === value
                ? "border-indigo-500 bg-indigo-50 shadow-sm"
                : "border-zinc-200 hover:border-indigo-300 hover:bg-zinc-50",
            )}
          >
            <input
              type="radio"
              name={`answer-${question.id}`}
              className="h-4 w-4 accent-indigo-600"
              checked={answer.value === value}
              onChange={() => onChange({ value })}
            />
            {value ? "True" : "False"}
          </label>
        ))}
      </fieldset>
    );
  }
  return (
    <div className="space-y-1.5">
      <label htmlFor={`answer-${question.id}`} className="text-sm font-medium text-zinc-900">
        Your answer
      </label>
      <Textarea
        id={`answer-${question.id}`}
        rows={6}
        maxLength={5000}
        value={answer.text ?? ""}
        aria-describedby={`answer-${question.id}-hint`}
        onChange={(e) => onChange({ text: e.target.value }, 800)}
      />
      <p id={`answer-${question.id}-hint`} className="text-xs text-zinc-500">
        Short answers aren&apos;t scored automatically — compare yours with the model answer after
        submitting.
      </p>
    </div>
  );
}

function Kbd({ children }: { children: string }) {
  return (
    <kbd className="rounded border border-zinc-300 bg-surface px-1.5 py-0.5 font-mono text-[11px] text-zinc-700 shadow-[0_1px_0] shadow-zinc-300">
      {children}
    </kbd>
  );
}

/** Visible list of the keyboard shortcuts that apply to the current question. */
function ShortcutHint({ type, optionCount }: { type: string; optionCount: number }) {
  const last = Math.min(optionCount, 9);
  return (
    <p className="hidden flex-wrap items-center justify-center gap-x-3 gap-y-1 text-xs text-zinc-500 sm:flex">
      <span className="flex items-center gap-1">
        <Kbd>←</Kbd>
        <Kbd>→</Kbd> move
      </span>
      {(type === "single_choice" || type === "multiple_select") && last > 0 && (
        <span className="flex items-center gap-1">
          <Kbd>1</Kbd>–<Kbd>{String(last)}</Kbd> or <Kbd>A</Kbd>–
          <Kbd>{String.fromCharCode(64 + last)}</Kbd> choose
        </span>
      )}
      {type === "true_false" && (
        <span className="flex items-center gap-1">
          <Kbd>T</Kbd> true · <Kbd>F</Kbd> false
        </span>
      )}
    </p>
  );
}
