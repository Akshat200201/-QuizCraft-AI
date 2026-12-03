import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoader } from "@/components/ui/spinner";
import { GenerationProgress } from "@/features/generation/generation-progress";

export const metadata: Metadata = { title: "Generating · QuizCraft AI" };

export default function GenerationPage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <GenerationProgress />
    </Suspense>
  );
}
