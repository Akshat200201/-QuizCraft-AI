import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoader } from "@/components/ui/spinner";
import { QuizEditor } from "@/features/quizzes/quiz-editor";

export const metadata: Metadata = { title: "Quiz · QuizCraft AI" };

export default function QuizPage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <QuizEditor />
    </Suspense>
  );
}
