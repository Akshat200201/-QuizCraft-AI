import type { Answer, QuestionType } from "@/lib/api/types";

export function isAnswered(type: QuestionType, answer: Answer | undefined | null): boolean {
  if (!answer) return false;
  if (type === "single_choice" || type === "multiple_select") {
    return (answer.option_ids?.length ?? 0) > 0;
  }
  if (type === "true_false") return typeof answer.value === "boolean";
  return Boolean(answer.text?.trim());
}

/** Payload for PUT /attempts/{id}/answers/{qid}; an empty answer clears it server-side. */
export function toPayload(type: QuestionType, answer: Answer): Answer {
  if (type === "single_choice" || type === "multiple_select") {
    return { option_ids: answer.option_ids ?? [] };
  }
  if (type === "true_false")
    return typeof answer.value === "boolean" ? { value: answer.value } : {};
  return answer.text?.trim() ? { text: answer.text } : {};
}
