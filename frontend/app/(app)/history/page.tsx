"use client";

import Link from "next/link";
import { useState } from "react";

import { Pagination } from "@/components/pagination";
import { ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Card, EmptyState, PageHeader } from "@/components/ui/feedback";
import { ListSkeleton } from "@/components/ui/skeleton";
import { useAttempts } from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import { ATTEMPT_STATUS, formatPercent } from "@/lib/labels";
import { formatDateTime } from "@/lib/utils";

export default function HistoryPage() {
  const [page, setPage] = useState(1);
  const [submittedOnly, setSubmittedOnly] = useState(false);
  const { data, error, isPending } = useAttempts({ page, submittedOnly });

  return (
    <>
      <PageHeader title="History" description="Every quiz attempt, newest first." />
      <label className="mb-4 flex items-center gap-2 text-sm text-zinc-700">
        <input
          type="checkbox"
          className="h-4 w-4 accent-indigo-600"
          checked={submittedOnly}
          onChange={(e) => {
            setSubmittedOnly(e.target.checked);
            setPage(1);
          }}
        />
        Only show submitted attempts
      </label>
      {isPending ? (
        <ListSkeleton rows={6} label="Loading history" />
      ) : error ? (
        <Alert tone="error" title="We couldn't load your history">
          {errorMessage(error)}
        </Alert>
      ) : data.items.length === 0 ? (
        <EmptyState
          title="No attempts yet"
          description="Publish a quiz and take it to track your scores."
          action={<ButtonLink href="/quizzes">Go to quizzes</ButtonLink>}
        />
      ) : (
        <>
          <Card className="animate-fade-in overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">Quiz attempts</caption>
              <thead>
                <tr className="border-b border-zinc-100 text-left text-xs text-zinc-500">
                  <th scope="col" className="px-4 py-3 font-medium">
                    Quiz
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Started
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Answered
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-medium">
                    Score
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {data.items.map((a) => (
                  <tr key={a.id} className="transition-colors hover:bg-zinc-50">
                    <th scope="row" className="px-4 py-3 text-left font-medium">
                      <Link
                        className="text-zinc-900 transition-colors hover:text-indigo-700 hover:underline"
                        href={
                          a.status === "in_progress"
                            ? `/attempts/${a.id}`
                            : `/attempts/${a.id}/result`
                        }
                      >
                        {a.quiz_title}
                      </Link>
                    </th>
                    <td className="px-4 py-3 text-zinc-700">{formatDateTime(a.started_at)}</td>
                    <td className="px-4 py-3 text-zinc-700">
                      {a.answered_count}/{a.question_count}
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={ATTEMPT_STATUS[a.status].tone}>
                        {ATTEMPT_STATUS[a.status].label}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-zinc-900">
                      {a.status === "in_progress" ? "—" : formatPercent(a.percentage)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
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
