"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Pagination } from "@/components/pagination";
import { Button, ButtonLink } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Alert, Badge, Card, EmptyState, PageHeader } from "@/components/ui/feedback";
import { ListSkeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { DocumentUpload } from "@/features/documents/document-upload";
import { documentApi, keys, useDocuments, useInvalidateQuizzes } from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import type { DocumentOut } from "@/lib/api/types";
import { DOCUMENT_STATUS, formatBytes } from "@/lib/labels";
import { formatDateTime } from "@/lib/utils";

export default function DocumentsPage() {
  const [page, setPage] = useState(1);
  const { data, error, isPending } = useDocuments({ page });
  const queryClient = useQueryClient();
  const invalidateQuizzes = useInvalidateQuizzes();
  const [toDelete, setToDelete] = useState<DocumentOut | null>(null);
  const [deleting, setDeleting] = useState(false);
  const toast = useToast();

  async function remove() {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await documentApi.remove(toDelete.id);
      await queryClient.invalidateQueries({ queryKey: keys.documents });
      void invalidateQuizzes();
      setToDelete(null);
      toast.success("Document deleted.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Documents"
        description="Upload study material and generate quizzes grounded in it. Files are stored privately."
      />
      <div className="mb-8">
        <DocumentUpload />
      </div>

      {isPending ? (
        <ListSkeleton label="Loading documents" />
      ) : error ? (
        <Alert tone="error" title="We couldn't load your documents">
          {errorMessage(error)}
        </Alert>
      ) : data.items.length === 0 ? (
        <EmptyState title="No documents yet" description="Uploaded files will appear here." />
      ) : (
        <>
          <Card className="animate-fade-in overflow-hidden">
            <ul className="divide-y divide-zinc-100">
              {data.items.map((doc) => (
                <li
                  key={doc.id}
                  className="flex flex-col gap-3 p-4 transition-colors hover:bg-zinc-50 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        href={`/documents/${doc.id}`}
                        className="truncate font-medium text-zinc-900 transition-colors hover:text-indigo-700 hover:underline"
                      >
                        {doc.filename}
                      </Link>
                      <Badge tone={DOCUMENT_STATUS[doc.status].tone}>
                        {DOCUMENT_STATUS[doc.status].label}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-zinc-500">
                      {doc.file_kind.toUpperCase()} · {formatBytes(doc.file_size)}
                      {doc.page_count ? ` · ${doc.page_count} pages` : ""} · uploaded{" "}
                      {formatDateTime(doc.created_at)}
                    </p>
                    {doc.status === "failed" && doc.error_message && (
                      <p className="mt-1 text-sm text-red-700">{doc.error_message}</p>
                    )}
                  </div>
                  <div className="flex gap-2">
                    {doc.status === "ready" && (
                      <ButtonLink size="sm" href={`/quizzes/new?document=${doc.id}`}>
                        Generate quiz
                      </ButtonLink>
                    )}
                    <Button size="sm" variant="ghost" onClick={() => setToDelete(doc)}>
                      Delete
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          </Card>
          <Pagination
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            onChange={setPage}
          />
        </>
      )}

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete this document?"
        tone="danger"
        confirmLabel="Delete document"
        loading={deleting}
        onCancel={() => setToDelete(null)}
        onConfirm={remove}
      >
        The file and its extracted text are removed. Quizzes generated from it keep their questions.
      </ConfirmDialog>
    </>
  );
}
