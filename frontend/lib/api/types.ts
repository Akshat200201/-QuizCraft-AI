/**
 * Hand-written mirrors of the backend's response/request schemas (see
 * backend/app/schemas). Kept in one file so drift is easy to spot in review.
 */

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export type QuestionType = "single_choice" | "multiple_select" | "true_false" | "short_answer";
export type RequestedQuestionType = QuestionType | "scenario_mcq";
export type Difficulty = "easy" | "medium" | "hard";
export type QuizMode = "technical" | "non_technical" | "auto";
export type QuizStatus = "draft" | "published" | "archived";
export type JobStatus = "queued" | "processing" | "completed" | "failed";
export type Variant =
  | "standard"
  | "scenario"
  | "concepts"
  | "code_output"
  | "code_comprehension"
  | "debugging"
  | "sql_reasoning"
  | "best_practices"
  | "programming_problem"
  | "knowledge_check"
  | "definitions"
  | "process_steps"
  | "application"
  | "reading_comprehension";

export interface OptionOut {
  id: string;
  text: string;
}

export interface SourceReference {
  status: "verified" | "unavailable";
  section_index: number | null;
  page: number | null;
  heading: string | null;
  excerpt: string | null;
}

export interface Question {
  id: string;
  position: number;
  question_type: QuestionType;
  variant: Variant;
  difficulty: Difficulty;
  prompt: string;
  context: string | null;
  code_language: string | null;
  code_snippet: string | null;
  options: OptionOut[];
  correct_option_ids: string[];
  correct_boolean: boolean | null;
  model_answer: string | null;
  rubric: string[];
  explanation: string;
  marks: number;
  source_reference: SourceReference | null;
  ai_generated: boolean;
  updated_at: string;
}

export interface QuestionInput {
  question_type: QuestionType;
  variant: Variant;
  difficulty: Difficulty;
  prompt: string;
  context: string | null;
  code_language: string | null;
  code_snippet: string | null;
  options: { text: string }[];
  correct_option_indexes: number[];
  correct_boolean: boolean | null;
  model_answer: string | null;
  rubric: string[];
  explanation: string;
  marks: number;
}

export interface QuizSummary {
  id: string;
  title: string;
  status: QuizStatus;
  mode: string;
  source_type: "topic" | "document" | "manual";
  topic: string | null;
  subject: string | null;
  question_count: number;
  created_at: string;
  updated_at: string;
  published_at: string | null;
}

export interface QuizDetail extends QuizSummary {
  description: string | null;
  audience: string | null;
  settings: Record<string, unknown>;
  source_document: { id: string | null; filename: string | null; available: boolean } | null;
  questions: Question[];
  total_marks: number;
  attempt_count: number;
}

export interface GenerationRequest {
  source_type: "topic" | "document";
  document_id?: string | null;
  title?: string | null;
  topic?: string | null;
  description?: string | null;
  subject?: string | null;
  audience?: string | null;
  mode: QuizMode;
  technical?: {
    programming_language?: string | null;
    framework?: string | null;
    skill_level?: "beginner" | "intermediate" | "advanced" | null;
  } | null;
  difficulty: { easy: number; medium: number; hard: number };
  question_count: number;
  question_types: RequestedQuestionType[];
  focus_areas: Variant[];
  instructions?: string | null;
}

export interface GenerationJob {
  id: string;
  status: JobStatus;
  source_type: "topic" | "document";
  quiz_id: string | null;
  document_id: string | null;
  questions_requested: number;
  questions_generated: number | null;
  warnings: string[];
  error: { code: string; message: string; retryable: boolean } | null;
  provider: string;
  model_name: string;
  prompt_version: string;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  latency_ms: number | null;
}

export interface ModeSuggestion {
  mode: "technical" | "non_technical";
  confidence: number;
  matched_terms: string[];
}

export type DocumentStatus = "processing" | "ready" | "failed";

export interface DocumentOut {
  id: string;
  filename: string;
  file_kind: "pdf" | "docx" | "txt";
  file_size: number;
  status: DocumentStatus;
  error_code: string | null;
  error_message: string | null;
  page_count: number | null;
  section_count: number | null;
  char_count: number | null;
  truncated: boolean;
  created_at: string;
  processed_at: string | null;
}

export interface DocumentPreview {
  document: DocumentOut;
  sections: {
    index: number;
    page: number | null;
    heading: string | null;
    content: string;
    char_count: number;
    clipped: boolean;
  }[];
  total_sections: number;
  page: number;
  page_size: number;
}

export type AttemptStatus = "in_progress" | "graded" | "needs_review";
export type QuestionOutcome = "correct" | "incorrect" | "unanswered" | "pending_review";

export interface Answer {
  option_ids?: string[] | null;
  value?: boolean | null;
  text?: string | null;
}

export interface TakingQuestion {
  id: string;
  position: number;
  question_type: QuestionType;
  variant: Variant;
  difficulty: Difficulty;
  prompt: string;
  context: string | null;
  code_language: string | null;
  code_snippet: string | null;
  options: OptionOut[];
  marks: number;
}

export interface AttemptSummary {
  id: string;
  quiz_id: string;
  quiz_title: string;
  status: AttemptStatus;
  started_at: string;
  submitted_at: string | null;
  score: number | null;
  max_score: number | null;
  percentage: number | null;
  question_count: number;
  answered_count: number;
}

export interface AttemptDetail extends AttemptSummary {
  quiz_description: string | null;
  questions: TakingQuestion[];
  answers: Record<string, Answer>;
}

export interface BreakdownRow {
  key: string;
  total: number;
  correct: number;
  incorrect: number;
  unanswered: number;
  pending_review: number;
  marks: number;
  max_marks: number;
  percentage: number | null;
}

export interface ResultQuestion extends TakingQuestion {
  outcome: QuestionOutcome;
  your_answer: Answer | null;
  correct_option_ids: string[];
  correct_boolean: boolean | null;
  model_answer: string | null;
  rubric: string[];
  explanation: string;
  marks_awarded: number | null;
  source_reference: SourceReference | null;
}

export interface AttemptResult extends AttemptSummary {
  correct_count: number;
  incorrect_count: number;
  unanswered_count: number;
  pending_review_count: number;
  by_difficulty: BreakdownRow[];
  by_type: BreakdownRow[];
  questions: ResultQuestion[];
}

export interface TrendPoint {
  attempt_id: string;
  quiz_id: string;
  quiz_title: string;
  submitted_at: string;
  percentage: number;
}

export interface DashboardSummary {
  quizzes_total: number;
  quizzes_draft: number;
  quizzes_published: number;
  documents_total: number;
  attempts_submitted: number;
  attempts_in_progress: number;
  average_percentage: number | null;
  recent_average_percentage: number | null;
  best_percentage: number | null;
  recent_quizzes: QuizSummary[];
  recent_attempts: AttemptSummary[];
  trend: TrendPoint[];
}

export interface QuizAnalytics {
  quiz_id: string;
  title: string;
  attempts_submitted: number;
  average_percentage: number | null;
  best_percentage: number | null;
  latest_percentage: number | null;
  trend: TrendPoint[];
  by_difficulty: {
    difficulty: Difficulty;
    correct: number;
    total: number;
    correct_rate: number | null;
  }[];
  questions: {
    question_id: string;
    position: number;
    prompt: string;
    difficulty: Difficulty;
    question_type: QuestionType;
    attempts: number;
    correct: number;
    unanswered: number;
    correct_rate: number | null;
  }[];
}
