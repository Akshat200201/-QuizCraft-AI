import type { Difficulty, Question, QuestionInput, QuestionType, Variant } from "@/lib/api/types";
import { CODE_VARIANTS } from "@/lib/labels";

export interface QuestionDraft {
  question_type: QuestionType;
  variant: Variant;
  difficulty: Difficulty;
  prompt: string;
  context: string;
  code_language: string;
  code_snippet: string;
  options: string[];
  correct: number[];
  correct_boolean: boolean | null;
  model_answer: string;
  rubric: string;
  explanation: string;
  marks: number;
}

export const EMPTY_DRAFT: QuestionDraft = {
  question_type: "single_choice",
  variant: "standard",
  difficulty: "medium",
  prompt: "",
  context: "",
  code_language: "",
  code_snippet: "",
  options: ["", "", "", ""],
  correct: [],
  correct_boolean: null,
  model_answer: "",
  rubric: "",
  explanation: "",
  marks: 1,
};

export function draftFromQuestion(q: Question): QuestionDraft {
  return {
    question_type: q.question_type,
    variant: q.variant,
    difficulty: q.difficulty,
    prompt: q.prompt,
    context: q.context ?? "",
    code_language: q.code_language ?? "",
    code_snippet: q.code_snippet ?? "",
    options: q.options.length ? q.options.map((o) => o.text) : ["", "", "", ""],
    correct: q.options
      .map((o, i) => (q.correct_option_ids.includes(o.id) ? i : -1))
      .filter((i) => i >= 0),
    correct_boolean: q.correct_boolean,
    model_answer: q.model_answer ?? "",
    rubric: q.rubric.join("\n"),
    explanation: q.explanation,
    marks: q.marks,
  };
}

export const hasOptions = (t: QuestionType) => t === "single_choice" || t === "multiple_select";

export type DraftErrors = Partial<Record<keyof QuestionDraft, string>>;

/** Mirrors QuestionInput validation on the backend. */
export function validateDraft(d: QuestionDraft): DraftErrors {
  const errors: DraftErrors = {};
  if (d.prompt.trim().length < 5) errors.prompt = "Write a question of at least 5 characters.";
  if (hasOptions(d.question_type)) {
    const filled = d.options.map((o) => o.trim()).filter(Boolean);
    if (filled.length < 2) errors.options = "Provide at least 2 answer options.";
    else if (new Set(filled.map((o) => o.toLowerCase())).size !== filled.length) {
      errors.options = "Answer options must be distinct.";
    }
    const correct = d.correct.filter((i) => d.options[i]?.trim());
    if (d.question_type === "single_choice" && correct.length !== 1) {
      errors.correct = "Mark exactly one correct option.";
    }
    if (d.question_type === "multiple_select" && correct.length < 1) {
      errors.correct = "Mark at least one correct option.";
    }
  }
  if (d.question_type === "true_false" && d.correct_boolean === null) {
    errors.correct_boolean = "Choose whether the statement is true or false.";
  }
  if (d.question_type === "short_answer" && !d.model_answer.trim()) {
    errors.model_answer = "Add a model answer to review responses against.";
  }
  if (CODE_VARIANTS.includes(d.variant) && !d.code_snippet.trim()) {
    errors.code_snippet = "Code questions need a code snippet.";
  }
  if (!Number.isInteger(d.marks) || d.marks < 1 || d.marks > 10) {
    errors.marks = "Marks must be a whole number from 1 to 10.";
  }
  if (d.question_type !== "short_answer" && !d.explanation.trim()) {
    errors.explanation = "Add an explanation so learners understand the answer.";
  }
  return errors;
}

export function draftToInput(d: QuestionDraft): QuestionInput {
  const optionTexts = hasOptions(d.question_type) ? d.options.map((o) => o.trim()) : [];
  // Drop blank options and remap correct indexes accordingly.
  const kept: string[] = [];
  const remap = new Map<number, number>();
  optionTexts.forEach((text, i) => {
    if (text) {
      remap.set(i, kept.length);
      kept.push(text);
    }
  });
  const blank = (s: string) => (s.trim() ? s.trim() : null);
  return {
    question_type: d.question_type,
    variant: d.variant,
    difficulty: d.difficulty,
    prompt: d.prompt.trim(),
    context: blank(d.context),
    code_language: blank(d.code_language),
    code_snippet: d.code_snippet.trim() ? d.code_snippet : null,
    options: kept.map((text) => ({ text })),
    correct_option_indexes: hasOptions(d.question_type)
      ? d.correct.filter((i) => remap.has(i)).map((i) => remap.get(i)!)
      : [],
    correct_boolean: d.question_type === "true_false" ? d.correct_boolean : null,
    model_answer: d.question_type === "short_answer" ? blank(d.model_answer) : null,
    rubric:
      d.question_type === "short_answer"
        ? d.rubric
            .split("\n")
            .map((r) => r.trim())
            .filter(Boolean)
            .slice(0, 10)
        : [],
    explanation: d.explanation.trim(),
    marks: d.marks,
  };
}
