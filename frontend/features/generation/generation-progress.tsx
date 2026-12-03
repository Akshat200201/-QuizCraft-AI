"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button, ButtonLink } from "@/components/ui/button";
import { Alert, Card, PageHeader } from "@/components/ui/feedback";
import { PageLoader, Spinner } from "@/components/ui/spinner";
import {
  generationApi,
  keys,
  useGenerationJob,
  useInvalidateQuizzes,
} from "@/features/quizzes/api";
import { errorMessage } from "@/lib/api/client";
import { cn } from "@/lib/utils";

const STAGES = [
  { status: "queued", label: "Queued" },
  { status: "processing", label: "Writing and checking questions" },
  { status: "completed", label: "Ready for review" },
] as const;

export function GenerationProgress() {
  const { jobId } = useParams<{ jobId: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const invalidate = useInvalidateQuizzes();
  const { data: job, error, isPending } = useGenerationJob(jobId);
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  useEffect(() => {
    if (job?.status === "completed" && job.quiz_id) {
      void invalidate();
      const timer = setTimeout(() => router.push(`/quizzes/${job.quiz_id}`), 1200);
      return () => clearTimeout(timer);
    }
  }, [job?.status, job?.quiz_id, router, invalidate]);

  async function retry() {
    setRetrying(true);
    setRetryError(null);
    try {
      const updated = await generationApi.retry(jobId);
      queryClient.setQueryData(keys.job(jobId), updated);
    } catch (err) {
      setRetryError(errorMessage(err));
    } finally {
      setRetrying(false);
    }
  }

  if (isPending) return <PageLoader />;
  if (error || !job) {
    return (
      <Alert
        tone="error"
        title="We couldn't find this generation"
        action={<ButtonLink href="/quizzes/new">Create a quiz</ButtonLink>}
      >
        {errorMessage(error)}
      </Alert>
    );
  }

  const activeIndex = STAGES.findIndex((s) => s.status === job.status);

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        title={job.status === "failed" ? "Generation failed" : "Generating your quiz"}
        description={`${job.questions_requested} questions requested from a ${job.source_type}.`}
      />
      <Card className="space-y-6 p-6">
        {job.status !== "failed" && (
          <ol className="space-y-3" aria-live="polite">
            {STAGES.map((stage, index) => {
              const done = index < activeIndex || job.status === "completed";
              const current = index === activeIndex && job.status !== "completed";
              return (
                <li key={stage.status} className="flex items-center gap-3 text-sm">
                  <span
                    aria-hidden="true"
                    className={cn(
                      "flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold",
                      done
                        ? "bg-emerald-600 text-white"
                        : current
                          ? "text-indigo-700"
                          : "bg-zinc-100 text-zinc-400",
                    )}
                  >
                    {done ? "✓" : current ? <Spinner size="sm" /> : index + 1}
                  </span>
                  <span
                    className={cn(
                      done || current ? "text-zinc-900" : "text-zinc-400",
                      current && "font-medium",
                    )}
                  >
                    {stage.label}
                    <span className="sr-only">
                      {done ? " (done)" : current ? " (in progress)" : ""}
                    </span>
                  </span>
                </li>
              );
            })}
          </ol>
        )}

        {job.status === "processing" && (
          <p className="text-sm text-zinc-600">
            This usually takes 10–60 seconds. You can leave this page; the quiz will appear in your
            list when it&apos;s ready.
          </p>
        )}

        {job.status === "completed" && (
          <Alert
            tone="success"
            title={`${job.questions_generated} questions generated`}
            action={<ButtonLink href={`/quizzes/${job.quiz_id}`}>Review quiz</ButtonLink>}
          >
            {job.warnings.length > 0 ? job.warnings.join(" ") : "Taking you to the review screen…"}
          </Alert>
        )}

        {job.status === "failed" && job.error && (
          <Alert
            tone="error"
            title={job.error.message}
            action={
              <div className="flex flex-wrap gap-2">
                {job.error.retryable && (
                  <Button onClick={retry} loading={retrying}>
                    Try again
                  </Button>
                )}
                <ButtonLink href="/quizzes/new" variant="secondary">
                  Change settings
                </ButtonLink>
              </div>
            }
          >
            {job.error.retryable
              ? "This is usually temporary. Your settings are kept if you try again."
              : "Adjust your settings or source and try again."}
          </Alert>
        )}
        {retryError && <Alert tone="error">{retryError}</Alert>}
      </Card>
    </div>
  );
}
