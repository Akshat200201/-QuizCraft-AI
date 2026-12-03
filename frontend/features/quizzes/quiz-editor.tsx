"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";

import { Button, ButtonLink } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Alert, Badge, Card, EmptyState, PageHeader } from "@/components/ui/feedback";
import { Input } from "@/components/ui/form";
import { ListSkeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { attemptApi, keys, quizApi, useInvalidateQuizzes, useQuiz } from "@/features/quizzes/api";
import { QuestionEditor } from "@/features/quizzes/question-editor";
import { draftFromQuestion } from "@/features/quizzes/question-form-state";
import {
  OptionList,
  QuestionMeta,
  QuestionStem,
  SourceRef,
} from "@/features/quizzes/question-view";
import { errorMessage } from "@/lib/api/client";
import type { Question, QuizDetail } from "@/lib/api/types";
import { MODE_LABELS, QUIZ_STATUS } from "@/lib/labels";
import { cn, formatDateTime } from "@/lib/utils";

type Pending = null | "publish" | "unpublish" | "duplicate" | "delete" | "take" | "title";

export function QuizEditor() {
  const { quizId } = useParams<{ quizId: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const invalidate = useInvalidateQuizzes();
  const { data: quiz, error, isPending } = useQuiz(quizId);
  const [pending, setPending] = useState<Pending>(null);
  const toast = useToast();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [editingId, setEditingId] = useState<string | "new" | null>(null);
  const [editingTitle, setEditingTitle] = useState<string | null>(null);

  async function setQuiz(updated: QuizDetail) {
    // Drop any in-flight fetch first so an older response can't overwrite this result.
    await queryClient.cancelQueries({ queryKey: keys.quiz(quizId) });
    queryClient.setQueryData(keys.quiz(quizId), updated);
    void invalidate();
  }

  async function refetchQuiz() {
    await queryClient.invalidateQueries({ queryKey: keys.quiz(quizId) });
    void invalidate();
  }

  async function run(kind: Exclude<Pending, null>, action: () => Promise<void>) {
    setPending(kind);
    try {
      await action();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setPending(null);
    }
  }

  if (isPending) return <ListSkeleton rows={5} label="Loading quiz" />;
  if (error || !quiz) {
    return (
      <Alert
        tone="error"
        title="We couldn't load this quiz"
        action={<ButtonLink href="/quizzes">Back to quizzes</ButtonLink>}
      >
        {errorMessage(error)}
      </Alert>
    );
  }

  const archived = quiz.status === "archived";
  const aiQuestions = quiz.questions.filter((q) => q.ai_generated).length;

  return (
    <>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-2">
            {quiz.title}
            <Badge tone={QUIZ_STATUS[quiz.status].tone}>{QUIZ_STATUS[quiz.status].label}</Badge>
          </span>
        }
        description={
          <>
            {quiz.questions.length} questions · {quiz.total_marks} marks ·{" "}
            {MODE_LABELS[quiz.mode] ?? quiz.mode}
            {quiz.topic ? ` · ${quiz.topic}` : ""} · updated {formatDateTime(quiz.updated_at)}
            {quiz.source_document && (
              <span className="block">
                Source document:{" "}
                {quiz.source_document.available && quiz.source_document.id ? (
                  <Link
                    className="text-indigo-700 underline"
                    href={`/documents/${quiz.source_document.id}`}
                  >
                    {quiz.source_document.filename}
                  </Link>
                ) : (
                  <span>{quiz.source_document.filename ?? "deleted"} (no longer available)</span>
                )}
              </span>
            )}
          </>
        }
        actions={
          <>
            {quiz.status === "published" && (
              <Button
                loading={pending === "take"}
                onClick={() =>
                  run("take", async () => {
                    const attempt = await attemptApi.start(quiz.id);
                    router.push(`/attempts/${attempt.id}`);
                  })
                }
              >
                Take quiz
              </Button>
            )}
            {quiz.status === "draft" && (
              <Button
                loading={pending === "publish"}
                onClick={() =>
                  run("publish", async () => {
                    await setQuiz(await quizApi.publish(quiz.id));
                    toast.success("Published. You can now take this quiz.");
                  })
                }
              >
                Publish
              </Button>
            )}
            {quiz.status === "published" && (
              <Button
                variant="secondary"
                loading={pending === "unpublish"}
                onClick={() =>
                  run("unpublish", async () => {
                    await setQuiz(await quizApi.unpublish(quiz.id));
                    toast.info("Unpublished. The quiz is a draft again.");
                  })
                }
              >
                Unpublish
              </Button>
            )}
            {quiz.attempt_count > 0 && (
              <ButtonLink variant="secondary" href={`/quizzes/${quiz.id}/analytics`}>
                Results
              </ButtonLink>
            )}
            <Button
              variant="secondary"
              loading={pending === "duplicate"}
              onClick={() =>
                run("duplicate", async () => {
                  const copy = await quizApi.duplicate(quiz.id);
                  void invalidate();
                  toast.success("Quiz duplicated. You're now editing the copy.");
                  router.push(`/quizzes/${copy.id}`);
                })
              }
            >
              Duplicate
            </Button>
            {!archived && (
              <Button variant="secondary" onClick={() => setEditingTitle(quiz.title)}>
                Rename
              </Button>
            )}
            {!archived && (
              <Button variant="danger" onClick={() => setConfirmDelete(true)}>
                Delete
              </Button>
            )}
          </>
        }
      />

      <div className="space-y-4">
        {editingTitle !== null && (
          <Card className="animate-fade-in-up p-4">
            <form
              className="flex flex-col gap-2 sm:flex-row sm:items-end"
              onSubmit={(e) => {
                e.preventDefault();
                void run("title", async () => {
                  await setQuiz(await quizApi.update(quiz.id, { title: editingTitle }));
                  setEditingTitle(null);
                  toast.success("Title updated.");
                });
              }}
            >
              <div className="flex-1 space-y-1.5">
                <label htmlFor="quiz-title" className="block text-sm font-medium text-zinc-900">
                  Quiz title
                </label>
                <Input
                  id="quiz-title"
                  value={editingTitle}
                  maxLength={200}
                  required
                  autoFocus
                  onChange={(e) => setEditingTitle(e.target.value)}
                />
              </div>
              <Button type="submit" loading={pending === "title"}>
                Save title
              </Button>
              <Button variant="ghost" onClick={() => setEditingTitle(null)}>
                Cancel
              </Button>
            </form>
          </Card>
        )}
        {aiQuestions > 0 && (
          <Alert tone="warning" title="Review AI-generated questions">
            {aiQuestions} question{aiQuestions === 1 ? " was" : "s were"} written by AI. AI can make
            mistakes — check answers and explanations before publishing or relying on them.
          </Alert>
        )}
        {archived && (
          <Alert tone="info">
            This quiz is archived because it was deleted after being attempted. Past results are
            kept.
          </Alert>
        )}

        {quiz.questions.length === 0 && editingId !== "new" ? (
          <EmptyState
            title="No questions yet"
            description="Add your first question to get started."
            action={!archived && <Button onClick={() => setEditingId("new")}>Add question</Button>}
          />
        ) : (
          <ol className="space-y-4">
            {quiz.questions.map((question, index) => (
              <li
                key={question.id}
                className="animate-fade-in-up"
                style={{ animationDelay: `${Math.min(index, 8) * 40}ms` }}
              >
                <QuestionCard
                  quizId={quiz.id}
                  question={question}
                  readOnly={archived}
                  editing={editingId === question.id}
                  onEdit={() => setEditingId(question.id)}
                  onDone={async (message) => {
                    setEditingId(null);
                    await refetchQuiz();
                    toast.success(message);
                  }}
                  onCancel={() => setEditingId(null)}
                  onError={toast.error}
                />
              </li>
            ))}
          </ol>
        )}

        {!archived && editingId === "new" && (
          <Card className="animate-fade-in-up p-5 ring-2 ring-indigo-200">
            <h2 className="mb-4 font-semibold text-zinc-900">New question</h2>
            <QuestionEditor
              submitLabel="Add question"
              onCancel={() => setEditingId(null)}
              onSubmit={async (input) => {
                await quizApi.addQuestion(quiz.id, input);
                setEditingId(null);
                await refetchQuiz();
                toast.success("Question added.");
              }}
            />
          </Card>
        )}
        {!archived && editingId !== "new" && quiz.questions.length > 0 && (
          <Button variant="secondary" onClick={() => setEditingId("new")}>
            + Add question
          </Button>
        )}
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this quiz?"
        tone="danger"
        confirmLabel="Delete quiz"
        loading={pending === "delete"}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() =>
          run("delete", async () => {
            const archives = quiz.attempt_count > 0;
            await quizApi.remove(quiz.id);
            setConfirmDelete(false);
            await invalidate();
            toast.success(archives ? "Quiz archived. Past results are kept." : "Quiz deleted.");
            router.push("/quizzes");
          })
        }
      >
        {quiz.attempt_count > 0
          ? "This quiz has attempts, so it will be archived and its results kept."
          : "This permanently removes the quiz and its questions."}
      </ConfirmDialog>
    </>
  );
}

function QuestionCard({
  quizId,
  question,
  readOnly,
  editing,
  onEdit,
  onDone,
  onCancel,
  onError,
}: {
  quizId: string;
  question: Question;
  readOnly: boolean;
  editing: boolean;
  onEdit: () => void;
  onDone: (message: string) => Promise<void>;
  onCancel: () => void;
  onError: (message: string) => void;
}) {
  const [busy, setBusy] = useState<null | "regenerate" | "delete">(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const headingId = `q-${question.id}`;

  async function act(kind: "regenerate" | "delete", fn: () => Promise<unknown>) {
    setBusy(kind);
    try {
      await fn();
      await onDone(kind === "delete" ? "Question deleted." : "Question regenerated.");
    } catch (err) {
      onError(errorMessage(err));
    } finally {
      setBusy(null);
      setConfirmDelete(false);
    }
  }

  return (
    <Card
      className={cn(
        "p-5 transition-shadow duration-200 hover:shadow-md",
        editing && "ring-2 ring-indigo-200",
      )}
    >
      <article aria-labelledby={headingId} className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <QuestionMeta
            type={question.question_type}
            difficulty={question.difficulty}
            variant={question.variant}
            marks={question.marks}
          >
            <span className="text-xs font-medium text-zinc-500">Q{question.position}</span>
            {question.ai_generated && <Badge tone="indigo">AI-generated</Badge>}
          </QuestionMeta>
          {!readOnly && !editing && (
            <div className="flex gap-1">
              <Button size="sm" variant="ghost" onClick={onEdit}>
                Edit
              </Button>
              <Button
                size="sm"
                variant="ghost"
                loading={busy === "regenerate"}
                onClick={() =>
                  act("regenerate", () => quizApi.regenerateQuestion(quizId, question.id))
                }
              >
                Regenerate
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(true)}>
                Delete
              </Button>
            </div>
          )}
        </div>

        {editing ? (
          <QuestionEditor
            initial={draftFromQuestion(question)}
            onCancel={onCancel}
            onSubmit={async (input) => {
              await quizApi.updateQuestion(quizId, question.id, input);
              await onDone("Question saved.");
            }}
          />
        ) : (
          <>
            <QuestionStem
              headingId={headingId}
              prompt={question.prompt}
              context={question.context}
              codeSnippet={question.code_snippet}
              codeLanguage={question.code_language}
            />
            {question.options.length > 0 && (
              <OptionList options={question.options} correctIds={question.correct_option_ids} />
            )}
            {question.question_type === "true_false" && (
              <p className="text-sm">
                Correct answer:{" "}
                <strong className="text-emerald-700">
                  {question.correct_boolean ? "True" : "False"}
                </strong>
              </p>
            )}
            {question.question_type === "short_answer" && (
              <div className="space-y-1 text-sm">
                <p>
                  <span className="font-medium">Model answer:</span> {question.model_answer}
                </p>
                {question.rubric.length > 0 && (
                  <ul className="list-disc pl-5 text-zinc-700">
                    {question.rubric.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            {question.explanation && (
              <p className="text-sm text-zinc-700">
                <span className="font-medium text-zinc-900">Explanation:</span>{" "}
                {question.explanation}
              </p>
            )}
            <SourceRef reference={question.source_reference} />
          </>
        )}
      </article>
      <ConfirmDialog
        open={confirmDelete}
        title="Delete this question?"
        tone="danger"
        confirmLabel="Delete"
        loading={busy === "delete"}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() => act("delete", () => quizApi.deleteQuestion(quizId, question.id))}
      />
    </Card>
  );
}
