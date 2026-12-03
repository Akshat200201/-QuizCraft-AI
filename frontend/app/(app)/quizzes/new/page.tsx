import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/ui/feedback";
import { PageLoader } from "@/components/ui/spinner";
import { CreateQuizWizard } from "@/features/generation/create-quiz-wizard";

export const metadata: Metadata = { title: "Create quiz · QuizCraft AI" };

export default function NewQuizPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="Create a quiz"
        description="Generate questions from a topic or one of your documents. You can edit everything afterwards."
      />
      <Suspense fallback={<PageLoader />}>
        <CreateQuizWizard />
      </Suspense>
    </div>
  );
}
