import type { BadgeTone } from "@/components/ui/feedback";
import type {
  AttemptStatus,
  Difficulty,
  DocumentStatus,
  QuestionOutcome,
  QuestionType,
  QuizStatus,
  RequestedQuestionType,
  Variant,
} from "@/lib/api/types";

export const QUESTION_TYPE_LABELS: Record<RequestedQuestionType, string> = {
  single_choice: "Multiple choice (one answer)",
  multiple_select: "Multiple select",
  true_false: "True / False",
  scenario_mcq: "Scenario-based MCQ",
  short_answer: "Short answer (manual review)",
};

export const QUESTION_TYPE_SHORT: Record<QuestionType, string> = {
  single_choice: "Single choice",
  multiple_select: "Multiple select",
  true_false: "True/False",
  short_answer: "Short answer",
};

export const DIFFICULTY_LABELS: Record<Difficulty, string> = {
  easy: "Easy",
  medium: "Medium",
  hard: "Hard",
};

export const DIFFICULTY_TONES: Record<Difficulty, BadgeTone> = {
  easy: "green",
  medium: "amber",
  hard: "red",
};

export const VARIANT_LABELS: Record<Variant, string> = {
  standard: "Standard",
  scenario: "Scenario",
  concepts: "Concepts",
  code_output: "Code output prediction",
  code_comprehension: "Code comprehension",
  debugging: "Debugging",
  sql_reasoning: "SQL / query reasoning",
  best_practices: "Best practices",
  programming_problem: "Programming problem",
  knowledge_check: "Knowledge check",
  definitions: "Definitions",
  process_steps: "Processes & steps",
  application: "Application",
  reading_comprehension: "Reading comprehension",
};

export const TECHNICAL_FOCUS: Variant[] = [
  "concepts",
  "code_output",
  "code_comprehension",
  "debugging",
  "sql_reasoning",
  "best_practices",
  "programming_problem",
];

export const NON_TECHNICAL_FOCUS: Variant[] = [
  "knowledge_check",
  "definitions",
  "scenario",
  "process_steps",
  "application",
  "reading_comprehension",
];

export const CODE_VARIANTS: Variant[] = [
  "code_output",
  "code_comprehension",
  "debugging",
  "sql_reasoning",
];

export const QUIZ_STATUS: Record<QuizStatus, { label: string; tone: BadgeTone }> = {
  draft: { label: "Draft", tone: "neutral" },
  published: { label: "Published", tone: "green" },
  archived: { label: "Archived", tone: "amber" },
};

export const DOCUMENT_STATUS: Record<DocumentStatus, { label: string; tone: BadgeTone }> = {
  processing: { label: "Processing", tone: "indigo" },
  ready: { label: "Ready", tone: "green" },
  failed: { label: "Failed", tone: "red" },
};

export const ATTEMPT_STATUS: Record<AttemptStatus, { label: string; tone: BadgeTone }> = {
  in_progress: { label: "In progress", tone: "indigo" },
  graded: { label: "Graded", tone: "green" },
  needs_review: { label: "Needs review", tone: "amber" },
};

export const OUTCOME: Record<QuestionOutcome, { label: string; tone: BadgeTone; icon: string }> = {
  correct: { label: "Correct", tone: "green", icon: "✓" },
  incorrect: { label: "Incorrect", tone: "red", icon: "✕" },
  unanswered: { label: "Unanswered", tone: "neutral", icon: "–" },
  pending_review: { label: "Needs review", tone: "amber", icon: "?" },
};

export const MODE_LABELS: Record<string, string> = {
  technical: "Technical",
  non_technical: "Non-technical",
  auto: "Auto-detect",
};

export function formatPercent(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : `${Math.round(value * 10) / 10}%`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
