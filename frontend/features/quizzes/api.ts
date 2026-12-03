import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";

import { api } from "@/lib/api/client";
import type {
  AttemptDetail,
  AttemptResult,
  AttemptSummary,
  Answer,
  DashboardSummary,
  DocumentOut,
  DocumentPreview,
  GenerationJob,
  GenerationRequest,
  ModeSuggestion,
  Page,
  Question,
  QuestionInput,
  QuizAnalytics,
  QuizDetail,
  QuizStatus,
  QuizSummary,
} from "@/lib/api/types";

function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const keys = {
  quizzes: ["quizzes"] as const,
  quizList: (params: object) => ["quizzes", "list", params] as const,
  quiz: (id: string) => ["quizzes", id] as const,
  analytics: (id: string) => ["quizzes", id, "analytics"] as const,
  job: (id: string) => ["generation", id] as const,
  documents: ["documents"] as const,
  documentList: (params: object) => ["documents", "list", params] as const,
  document: (id: string) => ["documents", id] as const,
  preview: (id: string, page: number) => ["documents", id, "preview", page] as const,
  attempts: ["attempts"] as const,
  attemptList: (params: object) => ["attempts", "list", params] as const,
  attempt: (id: string) => ["attempts", id] as const,
  result: (id: string) => ["attempts", id, "result"] as const,
  dashboard: ["dashboard"] as const,
};

// ------------------------------------------------------------------ quizzes

export interface QuizListParams {
  page: number;
  search?: string;
  status?: QuizStatus | "";
}

export function useQuizzes(params: QuizListParams) {
  return useQuery({
    queryKey: keys.quizList(params),
    queryFn: () =>
      api<Page<QuizSummary>>(
        `/quizzes${qs({ page: params.page, page_size: 12, search: params.search, status: params.status })}`,
      ),
    placeholderData: keepPreviousData,
  });
}

export function useQuiz(id: string) {
  return useQuery({ queryKey: keys.quiz(id), queryFn: () => api<QuizDetail>(`/quizzes/${id}`) });
}

export const quizApi = {
  create: (title: string) => api<QuizDetail>("/quizzes", { method: "POST", json: { title } }),
  update: (id: string, body: Partial<Pick<QuizDetail, "title" | "description" | "subject">>) =>
    api<QuizDetail>(`/quizzes/${id}`, { method: "PATCH", json: body }),
  publish: (id: string) => api<QuizDetail>(`/quizzes/${id}/publish`, { method: "POST" }),
  unpublish: (id: string) => api<QuizDetail>(`/quizzes/${id}/unpublish`, { method: "POST" }),
  duplicate: (id: string) => api<QuizDetail>(`/quizzes/${id}/duplicate`, { method: "POST" }),
  remove: (id: string) => api<void>(`/quizzes/${id}`, { method: "DELETE" }),
  addQuestion: (id: string, body: QuestionInput) =>
    api<Question>(`/quizzes/${id}/questions`, { method: "POST", json: body }),
  updateQuestion: (id: string, questionId: string, body: QuestionInput) =>
    api<Question>(`/quizzes/${id}/questions/${questionId}`, { method: "PATCH", json: body }),
  deleteQuestion: (id: string, questionId: string) =>
    api<void>(`/quizzes/${id}/questions/${questionId}`, { method: "DELETE" }),
  regenerateQuestion: (id: string, questionId: string) =>
    api<Question>(`/quizzes/${id}/questions/${questionId}/regenerate`, { method: "POST" }),
};

/** Invalidate quiz caches after a mutation so lists, detail and dashboard stay in sync. */
export function useInvalidateQuizzes() {
  const client = useQueryClient();
  // Stable identity: callers list this in effect dependencies.
  return useCallback(
    () =>
      Promise.all([
        client.invalidateQueries({ queryKey: keys.quizzes }),
        client.invalidateQueries({ queryKey: keys.dashboard }),
      ]),
    [client],
  );
}

export function useQuizAnalytics(id: string) {
  return useQuery({
    queryKey: keys.analytics(id),
    queryFn: () => api<QuizAnalytics>(`/quizzes/${id}/analytics`),
  });
}

// --------------------------------------------------------------- generation

export const generationApi = {
  create: (body: GenerationRequest, idempotencyKey: string) =>
    api<GenerationJob>("/quiz-generations", {
      method: "POST",
      json: body,
      headers: { "Idempotency-Key": idempotencyKey },
    }),
  retry: (id: string) => api<GenerationJob>(`/quiz-generations/${id}/retry`, { method: "POST" }),
  detectMode: (body: { topic?: string; description?: string; document_id?: string }) =>
    api<ModeSuggestion>("/quiz-generations/detect-mode", { method: "POST", json: body }),
};

export function useGenerationJob(id: string) {
  return useQuery({
    queryKey: keys.job(id),
    queryFn: () => api<GenerationJob>(`/quiz-generations/${id}`),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "completed" || status === "failed" ? false : 2000;
    },
  });
}

// ---------------------------------------------------------------- documents

export function useDocuments(params: { page: number; status?: string }) {
  return useQuery({
    queryKey: keys.documentList(params),
    queryFn: () =>
      api<Page<DocumentOut>>(
        `/documents${qs({ page: params.page, page_size: 20, status: params.status })}`,
      ),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.items.some((d) => d.status === "processing") ? 2000 : false,
  });
}

export function useDocument(id: string | null | undefined) {
  return useQuery({
    queryKey: keys.document(id ?? ""),
    queryFn: () => api<DocumentOut>(`/documents/${id}`),
    enabled: Boolean(id),
    refetchInterval: (query) => (query.state.data?.status === "processing" ? 2000 : false),
  });
}

export function useDocumentPreview(id: string, page: number, enabled = true) {
  return useQuery({
    queryKey: keys.preview(id, page),
    queryFn: () => api<DocumentPreview>(`/documents/${id}/preview${qs({ page, page_size: 5 })}`),
    enabled,
  });
}

export const documentApi = {
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api<DocumentOut>("/documents", { method: "POST", formData: form });
  },
  remove: (id: string) => api<void>(`/documents/${id}`, { method: "DELETE" }),
};

// ----------------------------------------------------------------- attempts

export const attemptApi = {
  start: (quizId: string) => api<AttemptDetail>(`/quizzes/${quizId}/attempts`, { method: "POST" }),
  saveAnswer: (attemptId: string, questionId: string, answer: Answer) =>
    api<Answer | null>(`/attempts/${attemptId}/answers/${questionId}`, {
      method: "PUT",
      json: answer,
    }),
  submit: (attemptId: string) =>
    api<AttemptResult>(`/attempts/${attemptId}/submit`, { method: "POST" }),
};

export function useAttempt(id: string) {
  return useQuery({
    queryKey: keys.attempt(id),
    queryFn: () => api<AttemptDetail>(`/attempts/${id}`),
    staleTime: Infinity,
  });
}

export function useAttemptResult(id: string) {
  return useQuery({
    queryKey: keys.result(id),
    queryFn: () => api<AttemptResult>(`/attempts/${id}/result`),
  });
}

export function useAttempts(params: { page: number; quizId?: string; submittedOnly?: boolean }) {
  return useQuery({
    queryKey: keys.attemptList(params),
    queryFn: () =>
      api<Page<AttemptSummary>>(
        `/attempts${qs({
          page: params.page,
          page_size: 20,
          quiz_id: params.quizId,
          submitted_only: params.submittedOnly || undefined,
        })}`,
      ),
    placeholderData: keepPreviousData,
  });
}

export function useDashboard() {
  return useQuery({
    queryKey: keys.dashboard,
    queryFn: () => api<DashboardSummary>("/dashboard/summary"),
  });
}

export function useSubmitAttempt(attemptId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => attemptApi.submit(attemptId),
    onSuccess: (result) => {
      client.setQueryData(keys.result(attemptId), result);
      void client.invalidateQueries({ queryKey: keys.attempts });
      void client.invalidateQueries({ queryKey: keys.dashboard });
      void client.invalidateQueries({ queryKey: keys.quizzes });
    },
  });
}
