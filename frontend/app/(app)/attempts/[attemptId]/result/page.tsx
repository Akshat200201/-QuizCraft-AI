import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoader } from "@/components/ui/spinner";
import { AttemptResultView } from "@/features/attempts/attempt-result";

export const metadata: Metadata = { title: "Results · QuizCraft AI" };

export default function AttemptResultPage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <AttemptResultView />
    </Suspense>
  );
}
