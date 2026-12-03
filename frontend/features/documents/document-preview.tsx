"use client";

import { useParams } from "next/navigation";
import { useState } from "react";

import { Pagination } from "@/components/pagination";
import { ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Card, PageHeader } from "@/components/ui/feedback";
import { PageLoader } from "@/components/ui/spinner";
import { useDocument, useDocumentPreview } from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import { DOCUMENT_STATUS, formatBytes } from "@/lib/labels";

export function DocumentPreviewPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const [page, setPage] = useState(1);
  const document = useDocument(documentId);
  const ready = document.data?.status === "ready";
  const preview = useDocumentPreview(documentId, page, ready);

  if (document.isPending) return <PageLoader />;
  if (document.error || !document.data) {
    return (
      <Alert
        tone="error"
        title="We couldn't load this document"
        action={<ButtonLink href="/documents">Back to documents</ButtonLink>}
      >
        {errorMessage(document.error)}
      </Alert>
    );
  }
  const doc = document.data;

  return (
    <>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-2 break-all">
            {doc.filename}
            <Badge tone={DOCUMENT_STATUS[doc.status].tone}>
              {DOCUMENT_STATUS[doc.status].label}
            </Badge>
          </span>
        }
        description={`${doc.file_kind.toUpperCase()} · ${formatBytes(doc.file_size)}${
          doc.page_count ? ` · ${doc.page_count} pages` : ""
        }${doc.section_count ? ` · ${doc.section_count} sections` : ""}`}
        actions={
          ready && <ButtonLink href={`/quizzes/new?document=${doc.id}`}>Generate quiz</ButtonLink>
        }
      />
      {doc.status === "processing" && (
        <Alert tone="info">Extracting text… this page updates automatically.</Alert>
      )}
      {doc.status === "failed" && (
        <Alert tone="error" title="Processing failed">
          {doc.error_message}
        </Alert>
      )}
      {doc.truncated && (
        <Alert tone="warning" className="mb-4">
          This document is very long. Only the first part was extracted and can be used for quizzes.
        </Alert>
      )}
      {ready &&
        (preview.isPending ? (
          <PageLoader />
        ) : preview.error ? (
          <Alert tone="error">{errorMessage(preview.error)}</Alert>
        ) : (
          <>
            <h2 className="mb-3 text-sm font-medium text-zinc-700">Extracted text preview</h2>
            <ol className="space-y-3">
              {preview.data.sections.map((section) => (
                <li key={section.index}>
                  <Card className="p-4">
                    <p className="mb-2 text-xs font-medium text-zinc-500">
                      Section {section.index + 1}
                      {section.page ? ` · page ${section.page}` : ""}
                      {section.heading ? ` · ${section.heading}` : ""}
                    </p>
                    <p className="text-sm whitespace-pre-line text-zinc-800">
                      {section.content}
                      {section.clipped && "…"}
                    </p>
                  </Card>
                </li>
              ))}
            </ol>
            <Pagination
              page={preview.data.page}
              pageSize={preview.data.page_size}
              total={preview.data.total_sections}
              onChange={setPage}
            />
          </>
        ))}
    </>
  );
}
