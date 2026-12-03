import type { GenerationRequest, QuizMode, RequestedQuestionType, Variant } from "@/lib/api/types";
import { NON_TECHNICAL_FOCUS, TECHNICAL_FOCUS } from "@/lib/labels";

export const MIN_QUESTIONS = 5;
export const MAX_QUESTIONS = 30;

export const DIFFICULTY_PRESETS = [
  { id: "balanced", label: "Balanced", mix: { easy: 30, medium: 50, hard: 20 } },
  { id: "gentle", label: "Mostly easy", mix: { easy: 60, medium: 30, hard: 10 } },
  { id: "challenge", label: "Challenging", mix: { easy: 10, medium: 40, hard: 50 } },
] as const;

export interface WizardState {
  sourceType: "topic" | "document";
  documentId: string | null;
  title: string;
  topic: string;
  description: string;
  subject: string;
  audience: string;
  mode: QuizMode;
  programmingLanguage: string;
  framework: string;
  skillLevel: "" | "beginner" | "intermediate" | "advanced";
  difficulty: { easy: number; medium: number; hard: number };
  questionCount: number;
  questionTypes: RequestedQuestionType[];
  focusAreas: Variant[];
  instructions: string;
}

export const INITIAL_STATE: WizardState = {
  sourceType: "topic",
  documentId: null,
  title: "",
  topic: "",
  description: "",
  subject: "",
  audience: "",
  mode: "auto",
  programmingLanguage: "",
  framework: "",
  skillLevel: "",
  difficulty: { easy: 30, medium: 50, hard: 20 },
  questionCount: 10,
  questionTypes: ["single_choice", "true_false"],
  focusAreas: [],
  instructions: "",
};

export type WizardErrors = Partial<Record<keyof WizardState | "form", string>>;

export function focusOptionsFor(state: Pick<WizardState, "mode" | "sourceType">): Variant[] {
  const base =
    state.mode === "technical"
      ? TECHNICAL_FOCUS
      : state.mode === "non_technical"
        ? NON_TECHNICAL_FOCUS
        : [];
  return base.filter((v) => v !== "reading_comprehension" || state.sourceType === "document");
}

/** Mirrors backend validation so users get instant, specific feedback. */
export function validateSource(state: WizardState): WizardErrors {
  const errors: WizardErrors = {};
  if (state.sourceType === "topic") {
    if (state.topic.trim().length < 2) errors.topic = "Enter a topic (at least 2 characters).";
    if (state.topic.length > 500) errors.topic = "Keep the topic under 500 characters.";
  } else if (!state.documentId) {
    errors.documentId = "Choose or upload a document.";
  }
  if (state.title.length > 200) errors.title = "Keep the title under 200 characters.";
  if (state.description.length > 2000) errors.description = "Keep this under 2000 characters.";
  return errors;
}

export function validateSettings(state: WizardState): WizardErrors {
  const errors: WizardErrors = {};
  const { easy, medium, hard } = state.difficulty;
  if ([easy, medium, hard].some((n) => !Number.isInteger(n) || n < 0 || n > 100)) {
    errors.difficulty = "Use whole numbers between 0 and 100.";
  } else if (easy + medium + hard !== 100) {
    errors.difficulty = `Percentages must add up to 100 (currently ${easy + medium + hard}).`;
  }
  if (
    !Number.isInteger(state.questionCount) ||
    state.questionCount < MIN_QUESTIONS ||
    state.questionCount > MAX_QUESTIONS
  ) {
    errors.questionCount = `Choose between ${MIN_QUESTIONS} and ${MAX_QUESTIONS} questions.`;
  }
  if (state.questionTypes.length === 0) errors.questionTypes = "Select at least one question type.";
  if (
    state.focusAreas.includes("programming_problem") &&
    !state.questionTypes.includes("short_answer")
  ) {
    errors.focusAreas = "Programming problems need the “Short answer” question type.";
  }
  if (state.instructions.length > 1000)
    errors.instructions = "Keep instructions under 1000 characters.";
  return errors;
}

function blank(value: string): string | null {
  return value.trim() ? value.trim() : null;
}

export function toRequest(state: WizardState): GenerationRequest {
  const technical =
    state.mode !== "non_technical" &&
    (state.programmingLanguage || state.framework || state.skillLevel)
      ? {
          programming_language: blank(state.programmingLanguage),
          framework: blank(state.framework),
          skill_level: state.skillLevel || null,
        }
      : null;
  return {
    source_type: state.sourceType,
    document_id: state.sourceType === "document" ? state.documentId : null,
    title: blank(state.title),
    topic: blank(state.topic),
    description: blank(state.description),
    subject: blank(state.subject),
    audience: blank(state.audience),
    mode: state.mode,
    technical,
    difficulty: state.difficulty,
    question_count: state.questionCount,
    question_types: state.questionTypes,
    focus_areas: state.focusAreas.filter((f) => focusOptionsFor(state).includes(f)),
    instructions: blank(state.instructions),
  };
}
