"use client";

import { useParams } from "next/navigation";

import { ScoreTrendChart } from "@/components/score-trend-chart";
import { StatTile } from "@/components/stat-tile";
import { ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Card, PageHeader } from "@/components/ui/feedback";
import { PageLoader } from "@/components/ui/spinner";
import { useQuizAnalytics } from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import {
  DIFFICULTY_LABELS,
  DIFFICULTY_TONES,
  QUESTION_TYPE_SHORT,
  formatPercent,
} from "@/lib/labels";

export function QuizAnalyticsView() {
  const { quizId } = useParams<{ quizId: string }>();
  const { data, error, isPending } = useQuizAnalytics(quizId);

  if (isPending) return <PageLoader />;
  if (error || !data) {
    return (
      <Alert
        tone="error"
        title="We couldn't load results"
        action={<ButtonLink href={`/quizzes/${quizId}`}>Back to quiz</ButtonLink>}
      >
        {errorMessage(error)}
      </Alert>
    );
  }

  return (
    <>
      <PageHeader
        title={`Results: ${data.title}`}
        description="Across your submitted attempts of this quiz."
        actions={
          <ButtonLink variant="secondary" href={`/quizzes/${quizId}`}>
            Back to quiz
          </ButtonLink>
        }
      />
      {data.attempts_submitted === 0 ? (
        <Alert tone="info">No submitted attempts yet.</Alert>
      ) : (
        <div className="space-y-8">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile label="Attempts" value={String(data.attempts_submitted)} />
            <StatTile label="Average" value={formatPercent(data.average_percentage)} />
            <StatTile label="Best" value={formatPercent(data.best_percentage)} />
            <StatTile label="Latest" value={formatPercent(data.latest_percentage)} />
          </div>
          <Card className="p-5">
            <ScoreTrendChart points={data.trend} title="Score over attempts" />
          </Card>
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="px-4 pt-4 text-left font-semibold text-zinc-900">
                By difficulty
              </caption>
              <thead>
                <tr className="text-left text-xs text-zinc-500">
                  <th scope="col" className="px-4 py-2 font-medium">
                    Difficulty
                  </th>
                  <th scope="col" className="px-4 py-2 font-medium">
                    Correct answers
                  </th>
                  <th scope="col" className="px-4 py-2 text-right font-medium">
                    Correct rate
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {data.by_difficulty.map((d) => (
                  <tr key={d.difficulty}>
                    <th scope="row" className="px-4 py-2 text-left">
                      <Badge tone={DIFFICULTY_TONES[d.difficulty]}>
                        {DIFFICULTY_LABELS[d.difficulty]}
                      </Badge>
                    </th>
                    <td className="px-4 py-2">
                      {d.correct}/{d.total}
                    </td>
                    <td className="px-4 py-2 text-right">{formatPercent(d.correct_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="px-4 pt-4 text-left font-semibold text-zinc-900">
                Questions (lowest correct rate shows where to revise)
              </caption>
              <thead>
                <tr className="text-left text-xs text-zinc-500">
                  <th scope="col" className="px-4 py-2 font-medium">
                    #
                  </th>
                  <th scope="col" className="px-4 py-2 font-medium">
                    Question
                  </th>
                  <th scope="col" className="px-4 py-2 font-medium">
                    Type
                  </th>
                  <th scope="col" className="px-4 py-2 font-medium">
                    Unanswered
                  </th>
                  <th scope="col" className="px-4 py-2 text-right font-medium">
                    Correct rate
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {data.questions.map((q) => (
                  <tr key={q.question_id}>
                    <td className="px-4 py-2 text-zinc-500">{q.position}</td>
                    <th
                      scope="row"
                      className="max-w-md px-4 py-2 text-left font-normal text-zinc-900"
                    >
                      <span className="line-clamp-2">{q.prompt}</span>
                    </th>
                    <td className="px-4 py-2 whitespace-nowrap text-zinc-700">
                      {QUESTION_TYPE_SHORT[q.question_type]}
                    </td>
                    <td className="px-4 py-2">{q.unanswered}</td>
                    <td className="px-4 py-2 text-right">
                      {q.correct_rate === null ? "Manual review" : formatPercent(q.correct_rate)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}
    </>
  );
}
