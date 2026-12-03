import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoader } from "@/components/ui/spinner";
import { QuizAnalyticsView } from "@/features/quizzes/quiz-analytics";

export const metadata: Metadata = { title: "Quiz results · QuizCraft AI" };

export default function QuizAnalyticsPage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <QuizAnalyticsView />
    </Suspense>
  );
}
