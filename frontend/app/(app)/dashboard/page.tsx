"use client";

import Link from "next/link";

import { Icon } from "@/components/icons";
import { ScoreTrendChart } from "@/components/score-trend-chart";
import { StatTile } from "@/components/stat-tile";
import { ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Card, EmptyState, PageHeader } from "@/components/ui/feedback";
import { StatGridSkeleton } from "@/components/ui/skeleton";
import { useCurrentUser } from "@/features/auth/api";
import { useDashboard } from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import { ATTEMPT_STATUS, QUIZ_STATUS, formatPercent } from "@/lib/labels";
import { formatDate } from "@/lib/utils";

export default function DashboardPage() {
  const { data: user } = useCurrentUser();
  const { data, error, isPending } = useDashboard();

  return (
    <>
      <PageHeader
        title={`Welcome${user ? `, ${user.display_name}` : ""}`}
        description="Create a quiz from a topic or a document, then practise and track your progress."
        actions={<ButtonLink href="/quizzes/new">Create quiz</ButtonLink>}
      />
      {isPending ? (
        <StatGridSkeleton />
      ) : error ? (
        <Alert tone="error" title="We couldn't load your dashboard">
          {errorMessage(error)}
        </Alert>
      ) : data.quizzes_total === 0 && data.attempts_submitted === 0 ? (
        <EmptyState
          title="No quizzes yet"
          description="Generate a quiz from any topic, or upload a PDF, DOCX or TXT file to build one from your notes."
          action={<ButtonLink href="/quizzes/new">Create your first quiz</ButtonLink>}
        />
      ) : (
        <div className="animate-fade-in space-y-8">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile
              label="Quizzes"
              icon={<Icon name="quiz" />}
              value={String(data.quizzes_total)}
              hint={`${data.quizzes_published} published · ${data.quizzes_draft} drafts`}
            />
            <StatTile
              label="Attempts completed"
              icon={<Icon name="check" />}
              value={String(data.attempts_submitted)}
              hint={
                data.attempts_in_progress ? `${data.attempts_in_progress} in progress` : undefined
              }
            />
            <StatTile
              label="Recent average"
              icon={<Icon name="trend" />}
              value={formatPercent(data.recent_average_percentage)}
              hint="Last 5 graded attempts"
            />
            <StatTile
              label="Best score"
              icon={<Icon name="trophy" />}
              value={formatPercent(data.best_percentage)}
              hint={`Overall average ${formatPercent(data.average_percentage)}`}
            />
          </div>

          <Card className="p-5">
            <ScoreTrendChart points={data.trend} title="Score trend (recent attempts)" />
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <section aria-labelledby="recent-quizzes">
              <div className="mb-3 flex items-center justify-between">
                <h2 id="recent-quizzes" className="font-semibold text-zinc-900">
                  Recent quizzes
                </h2>
                <Link
                  href="/quizzes"
                  className="text-sm font-medium text-indigo-700 hover:underline"
                >
                  View all
                </Link>
              </div>
              <Card className="overflow-hidden">
                {data.recent_quizzes.length === 0 ? (
                  <p className="p-4 text-sm text-zinc-600">No quizzes yet.</p>
                ) : (
                  <ul className="divide-y divide-zinc-100">
                    {data.recent_quizzes.map((quiz) => (
                      <li
                        key={quiz.id}
                        className="flex items-center justify-between gap-3 p-4 transition-colors hover:bg-zinc-50"
                      >
                        <div className="min-w-0">
                          <Link
                            href={`/quizzes/${quiz.id}`}
                            className="block truncate font-medium text-zinc-900 transition-colors hover:text-indigo-700"
                          >
                            {quiz.title}
                          </Link>
                          <p className="text-xs text-zinc-500">
                            {quiz.question_count} questions · {formatDate(quiz.updated_at)}
                          </p>
                        </div>
                        <Badge tone={QUIZ_STATUS[quiz.status].tone}>
                          {QUIZ_STATUS[quiz.status].label}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </section>
            <section aria-labelledby="recent-attempts">
              <div className="mb-3 flex items-center justify-between">
                <h2 id="recent-attempts" className="font-semibold text-zinc-900">
                  Recent attempts
                </h2>
                <Link
                  href="/history"
                  className="text-sm font-medium text-indigo-700 hover:underline"
                >
                  History
                </Link>
              </div>
              <Card className="overflow-hidden">
                {data.recent_attempts.length === 0 ? (
                  <p className="p-4 text-sm text-zinc-600">
                    Publish a quiz and take it to see results here.
                  </p>
                ) : (
                  <ul className="divide-y divide-zinc-100">
                    {data.recent_attempts.map((a) => (
                      <li
                        key={a.id}
                        className="flex items-center justify-between gap-3 p-4 transition-colors hover:bg-zinc-50"
                      >
                        <div className="min-w-0">
                          <Link
                            href={
                              a.status === "in_progress"
                                ? `/attempts/${a.id}`
                                : `/attempts/${a.id}/result`
                            }
                            className="block truncate font-medium text-zinc-900 transition-colors hover:text-indigo-700"
                          >
                            {a.quiz_title}
                          </Link>
                          <p className="text-xs text-zinc-500">{formatDate(a.started_at)}</p>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium text-zinc-900">
                            {formatPercent(a.percentage)}
                          </span>
                          <Badge tone={ATTEMPT_STATUS[a.status].tone}>
                            {ATTEMPT_STATUS[a.status].label}
                          </Badge>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </section>
          </div>
        </div>
      )}
    </>
  );
}
