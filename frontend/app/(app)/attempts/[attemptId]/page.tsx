import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoader } from "@/components/ui/spinner";
import { TakeQuiz } from "@/features/attempts/take-quiz";

export const metadata: Metadata = { title: "Take quiz · QuizCraft AI" };

export default function AttemptPage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <TakeQuiz />
    </Suspense>
  );
}
