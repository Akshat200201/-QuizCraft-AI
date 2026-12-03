import type { Metadata } from "next";
import { Suspense } from "react";

import { PageLoader } from "@/components/ui/spinner";
import { DocumentPreviewPage } from "@/features/documents/document-preview";

export const metadata: Metadata = { title: "Document · QuizCraft AI" };

export default function DocumentPage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <DocumentPreviewPage />
    </Suspense>
  );
}
