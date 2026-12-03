"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useDeferredValue, useState } from "react";

import { Pagination } from "@/components/pagination";
import { Button, ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Card, EmptyState, PageHeader } from "@/components/ui/feedback";
import { Input, Select } from "@/components/ui/form";
import { CardGridSkeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { quizApi, useInvalidateQuizzes, useQuizzes } from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import type { QuizStatus } from "@/lib/api/types";
import { MODE_LABELS, QUIZ_STATUS } from "@/lib/labels";
import { cn, formatDate } from "@/lib/utils";

export default function QuizzesPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<QuizStatus | "">("");
  const deferredSearch = useDeferredValue(search.trim());
  const { data, error, isPending, isFetching } = useQuizzes({
    page,
    search: deferredSearch,
    status,
  });
  const filtered = Boolean(deferredSearch || status);
  const router = useRouter();
  const invalidate = useInvalidateQuizzes();
  const [creating, setCreating] = useState(false);
  const toast = useToast();

  async function createBlank() {
    setCreating(true);
    try {
      const quiz = await quizApi.create("Untitled quiz");
      void invalidate();
      router.push(`/quizzes/${quiz.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
      setCreating(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Quizzes"
        description="Review, edit, publish and take your quizzes."
        actions={
          <>
            <Button variant="secondary" onClick={createBlank} loading={creating}>
              Blank quiz
            </Button>
            <ButtonLink href="/quizzes/new">Create quiz</ButtonLink>
          </>
        }
      />
      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <label className="sr-only" htmlFor="quiz-search">
          Search quizzes
        </label>
        <Input
          id="quiz-search"
          type="search"
          placeholder="Search by title, topic or subject"
          value={search}
          maxLength={100}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
        <label className="sr-only" htmlFor="quiz-status">
          Filter by status
        </label>
        <Select
          id="quiz-status"
          className="sm:max-w-48"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value as QuizStatus | "");
            setPage(1);
          }}
        >
          <option value="">All statuses</option>
          <option value="draft">Drafts</option>
          <option value="published">Published</option>
          <option value="archived">Archived</option>
        </Select>
      </div>

      {isPending ? (
        <CardGridSkeleton label="Loading quizzes" />
      ) : error ? (
        <Alert tone="error" title="We couldn't load your quizzes">
          {errorMessage(error)}
        </Alert>
      ) : data.items.length === 0 ? (
        <EmptyState
          title={filtered ? "No quizzes match" : "No quizzes yet"}
          description={
            filtered
              ? "Try a different search or status."
              : "Generate your first quiz from a topic or a document."
          }
          action={!filtered && <ButtonLink href="/quizzes/new">Create quiz</ButtonLink>}
        />
      ) : (
        <>
          <ul
            className={cn(
              "grid gap-4 transition-opacity duration-200 sm:grid-cols-2 lg:grid-cols-3",
              isFetching && "opacity-60",
            )}
            aria-busy={isFetching || undefined}
          >
            {data.items.map((quiz, index) => (
              <li
                key={quiz.id}
                className="animate-fade-in-up"
                style={{ animationDelay: `${Math.min(index, 11) * 35}ms` }}
              >
                <Card className="group relative h-full p-5 transition-all duration-200 focus-within:ring-2 focus-within:ring-indigo-600 hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-md">
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      href={`/quizzes/${quiz.id}`}
                      className="font-semibold text-zinc-900 transition-colors group-hover:text-indigo-700 after:absolute after:inset-0 focus:outline-none"
                    >
                      <span className="line-clamp-2">{quiz.title}</span>
                    </Link>
                    <Badge tone={QUIZ_STATUS[quiz.status].tone}>
                      {QUIZ_STATUS[quiz.status].label}
                    </Badge>
                  </div>
                  <p className="mt-2 text-sm text-zinc-600">
                    {quiz.question_count} questions · {MODE_LABELS[quiz.mode] ?? quiz.mode}
                    {quiz.subject ? ` · ${quiz.subject}` : ""}
                  </p>
                  <p className="mt-1 text-xs text-zinc-500">
                    {quiz.source_type === "document"
                      ? "From a document"
                      : quiz.source_type === "manual"
                        ? "Written manually"
                        : "From a topic"}{" "}
                    · updated {formatDate(quiz.updated_at)}
                  </p>
                </Card>
              </li>
            ))}
          </ul>
          <Pagination
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            onChange={setPage}
          />
        </>
      )}
    </>
  );
}
