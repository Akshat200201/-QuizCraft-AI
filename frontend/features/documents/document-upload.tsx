"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useId, useRef, useState, type DragEvent } from "react";

import { Alert } from "@/components/ui/feedback";
import { Spinner } from "@/components/ui/spinner";
import { useToast } from "@/components/ui/toast";
import { documentApi, keys } from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import type { DocumentOut } from "@/lib/api/types";
import { cn } from "@/lib/utils";

export const ACCEPT = ".pdf,.docx,.txt,.md";
export const MAX_UPLOAD_MB = Number(process.env.NEXT_PUBLIC_MAX_UPLOAD_MB ?? 20);
const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt", ".md"];

/** Client-side pre-checks only; the server re-validates type, signature and size. */
export function precheckFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext))) {
    return "Unsupported file type. Upload a PDF, DOCX or TXT file.";
  }
  if (file.size === 0) return "The file is empty.";
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
    return `The file is larger than the ${MAX_UPLOAD_MB} MB limit.`;
  }
  return null;
}

export function DocumentUpload({
  onUploaded,
  compact = false,
}: {
  onUploaded?: (document: DocumentOut) => void;
  compact?: boolean;
}) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const toast = useToast();
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handle(file: File | undefined) {
    if (!file) return;
    setError(null);
    const problem = precheckFile(file);
    if (problem) {
      setError(problem);
      return;
    }
    setUploading(file.name);
    try {
      const document = await documentApi.upload(file);
      await queryClient.invalidateQueries({ queryKey: keys.documents });
      void queryClient.invalidateQueries({ queryKey: keys.dashboard });
      toast.success("Document uploaded. Extracting text…");
      onUploaded?.(document);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUploading(null);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    void handle(event.dataTransfer.files[0]);
  }

  return (
    <div className="space-y-3">
      <label
        htmlFor={inputId}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={cn(
          "group flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 text-center transition-all duration-200",
          "focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-200",
          compact ? "py-6" : "py-10",
          dragging
            ? "scale-[1.01] border-indigo-500 bg-indigo-50"
            : "border-zinc-300 hover:border-indigo-400 hover:bg-zinc-50",
          uploading && "pointer-events-none opacity-70",
        )}
      >
        {uploading ? (
          <Spinner label={`Uploading ${uploading}…`} />
        ) : (
          <>
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.5}
              aria-hidden="true"
              className={cn(
                "mb-2 h-8 w-8 text-zinc-400 transition-transform duration-200 group-hover:-translate-y-0.5 group-hover:text-indigo-500",
                dragging && "-translate-y-1 text-indigo-500",
              )}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 16.5V4.5m0 0-4.5 4.5M12 4.5l4.5 4.5M3.75 15v2.25A2.25 2.25 0 0 0 6 19.5h12a2.25 2.25 0 0 0 2.25-2.25V15"
              />
            </svg>
            <span className="text-sm font-medium text-indigo-700">Choose a file</span>
            <span className="text-sm text-zinc-600"> or drag it here</span>
            <span className="mt-1 text-xs text-zinc-500">
              PDF, DOCX or TXT · up to {MAX_UPLOAD_MB} MB · text-based PDFs only (no OCR yet)
            </span>
          </>
        )}
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept={ACCEPT}
          className="sr-only"
          disabled={Boolean(uploading)}
          onChange={(event) => void handle(event.target.files?.[0])}
        />
      </label>
      {error && (
        <Alert tone="error" title="Upload failed">
          {error}
        </Alert>
      )}
    </div>
  );
}
