import { describe, expect, it } from "vitest";

import { isAnswered, toPayload } from "@/features/attempts/answer-utils";
import {
  EMPTY_DRAFT,
  draftFromQuestion,
  draftToInput,
  validateDraft,
} from "@/features/quizzes/question-form-state";
import type { Question } from "@/lib/api/types";

const base = { ...EMPTY_DRAFT, prompt: "Which planet is largest?", explanation: "Jupiter." };

describe("question editor validation", () => {
  it("requires options and exactly one answer for single choice", () => {
    expect(validateDraft({ ...base, options: ["A", "", "", ""] }).options).toBeDefined();
    expect(validateDraft({ ...base, options: ["A", "a"], correct: [0] }).options).toContain(
      "distinct",
    );
    expect(validateDraft({ ...base, options: ["A", "B"], correct: [] }).correct).toBeDefined();
    expect(validateDraft({ ...base, options: ["A", "B"], correct: [1] })).toEqual({});
  });

  it("validates true/false, short answer and code questions", () => {
    expect(validateDraft({ ...base, question_type: "true_false" }).correct_boolean).toBeDefined();
    expect(validateDraft({ ...base, question_type: "short_answer" }).model_answer).toBeDefined();
    expect(
      validateDraft({ ...base, options: ["A", "B"], correct: [0], variant: "debugging" })
        .code_snippet,
    ).toBeDefined();
  });

  it("drops blank options and remaps answer indexes", () => {
    const input = draftToInput({ ...base, options: ["", "Mars", "", "Jupiter"], correct: [3] });
    expect(input.options).toEqual([{ text: "Mars" }, { text: "Jupiter" }]);
    expect(input.correct_option_indexes).toEqual([1]);
    expect(input.correct_boolean).toBeNull();
    expect(input.rubric).toEqual([]);
  });

  it("round-trips an existing question", () => {
    const question = {
      question_type: "multiple_select",
      variant: "standard",
      difficulty: "hard",
      prompt: "Pick gas giants",
      context: null,
      code_language: null,
      code_snippet: null,
      options: [
        { id: "o1", text: "Jupiter" },
        { id: "o2", text: "Mars" },
        { id: "o3", text: "Saturn" },
      ],
      correct_option_ids: ["o1", "o3"],
      correct_boolean: null,
      model_answer: null,
      rubric: [],
      explanation: "Both are gas giants.",
      marks: 2,
    } as unknown as Question;
    const input = draftToInput(draftFromQuestion(question));
    expect(input.correct_option_indexes).toEqual([0, 2]);
    expect(input.marks).toBe(2);
  });
});

describe("attempt answers", () => {
  it("detects answered state per type", () => {
    expect(isAnswered("single_choice", { option_ids: [] })).toBe(false);
    expect(isAnswered("true_false", { value: false })).toBe(true);
    expect(isAnswered("short_answer", { text: "   " })).toBe(false);
  });

  it("builds clearing payloads", () => {
    expect(toPayload("true_false", {})).toEqual({});
    expect(toPayload("short_answer", { text: " " })).toEqual({});
    expect(toPayload("multiple_select", {})).toEqual({ option_ids: [] });
  });
});
