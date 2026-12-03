"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState, type ReactNode } from "react";

import { Button, ButtonLink } from "@/components/ui/button";
import { Alert, Badge, Card } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea, describedBy } from "@/components/ui/form";
import { Spinner } from "@/components/ui/spinner";
import { DocumentUpload } from "@/features/documents/document-upload";
import {
  DIFFICULTY_PRESETS,
  INITIAL_STATE,
  MAX_QUESTIONS,
  MIN_QUESTIONS,
  focusOptionsFor,
  toRequest,
  validateSettings,
  validateSource,
  type WizardErrors,
  type WizardState,
} from "@/features/generation/wizard-state";
import { generationApi, useDocument, useDocuments } from "@/features/quizzes/api";
import { ApiError, errorMessage, fieldErrors } from "@/lib/api/client";
import type { ModeSuggestion, QuizMode, RequestedQuestionType, Variant } from "@/lib/api/types";
import {
  DIFFICULTY_LABELS,
  DOCUMENT_STATUS,
  MODE_LABELS,
  QUESTION_TYPE_LABELS,
  VARIANT_LABELS,
  formatBytes,
} from "@/lib/labels";
import { cn } from "@/lib/utils";

const STEPS = ["Source", "Settings", "Review"] as const;
const ALL_TYPES = Object.keys(QUESTION_TYPE_LABELS) as RequestedQuestionType[];

function newKey(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
}

function Fieldset({
  legend,
  hint,
  error,
  children,
}: {
  legend: string;
  hint?: ReactNode;
  error?: string;
  children: ReactNode;
}) {
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium text-zinc-900">{legend}</legend>
      {hint && <p className="text-xs text-zinc-500">{hint}</p>}
      {children}
      {error && (
        <p role="alert" className="text-xs font-medium text-red-700">
          {error}
        </p>
      )}
    </fieldset>
  );
}

function ChoiceCard({
  name,
  checked,
  onChange,
  title,
  description,
  type = "radio",
  disabled,
}: {
  name: string;
  checked: boolean;
  onChange: () => void;
  title: string;
  description?: string;
  type?: "radio" | "checkbox";
  disabled?: boolean;
}) {
  return (
    <label
      className={cn(
        "flex cursor-pointer gap-3 rounded-lg border p-3 text-sm transition-all duration-150",
        "focus-within:ring-2 focus-within:ring-indigo-200",
        checked
          ? "border-indigo-500 bg-indigo-50 shadow-sm"
          : "border-zinc-200 hover:-translate-y-px hover:border-indigo-300 hover:shadow-sm",
        disabled && "cursor-not-allowed opacity-50 hover:translate-y-0 hover:shadow-none",
      )}
    >
      <input
        type={type}
        name={name}
        checked={checked}
        onChange={onChange}
        disabled={disabled}
        className="mt-0.5 h-4 w-4 accent-indigo-600"
      />
      <span>
        <span className="block font-medium text-zinc-900">{title}</span>
        {description && <span className="block text-xs text-zinc-600">{description}</span>}
      </span>
    </label>
  );
}

function DocumentPicker({
  value,
  onChange,
  error,
}: {
  value: string | null;
  onChange: (id: string | null) => void;
  error?: string;
}) {
  const { data, isPending } = useDocuments({ page: 1 });
  const selected = useDocument(value);
  const documents = data?.items.filter((d) => d.status !== "failed") ?? [];
  const current = selected.data;

  return (
    <div className="space-y-4">
      {isPending ? (
        <Spinner label="Loading your documents…" />
      ) : documents.length > 0 ? (
        <Field
          id="document"
          label="Use an uploaded document"
          error={error}
          hint="Only documents that finished processing can be used."
        >
          <Select
            id="document"
            value={value ?? ""}
            invalid={Boolean(error)}
            aria-describedby={describedBy("document", error, true)}
            onChange={(event) => onChange(event.target.value || null)}
          >
            <option value="">Select a document…</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>
                {d.filename} ({DOCUMENT_STATUS[d.status].label})
              </option>
            ))}
          </Select>
        </Field>
      ) : (
        error && (
          <p role="alert" className="text-xs font-medium text-red-700">
            {error}
          </p>
        )
      )}
      <div>
        <p className="mb-2 text-sm font-medium text-zinc-900">Or upload a new one</p>
        <DocumentUpload compact onUploaded={(doc) => onChange(doc.id)} />
      </div>
      {current && (
        <div className="rounded-lg bg-zinc-50 p-3 text-sm" aria-live="polite">
          <div className="flex items-center gap-2">
            <span className="font-medium text-zinc-900">{current.filename}</span>
            <Badge tone={DOCUMENT_STATUS[current.status].tone}>
              {DOCUMENT_STATUS[current.status].label}
            </Badge>
          </div>
          {current.status === "processing" && (
            <p className="mt-1 text-zinc-600">Extracting text… this usually takes a few seconds.</p>
          )}
          {current.status === "ready" && (
            <p className="mt-1 text-zinc-600">
              {formatBytes(current.file_size)} · {current.section_count} sections
              {current.page_count ? ` · ${current.page_count} pages` : ""}
              {current.truncated && " · very long: only the first part will be used"}
            </p>
          )}
          {current.status === "failed" && (
            <p className="mt-1 text-red-700">{current.error_message}</p>
          )}
        </div>
      )}
    </div>
  );
}

export function CreateQuizWizard() {
  const router = useRouter();
  const params = useSearchParams();
  const preselected = params.get("document");
  const [state, setState] = useState<WizardState>(() =>
    preselected
      ? { ...INITIAL_STATE, sourceType: "document", documentId: preselected }
      : INITIAL_STATE,
  );
  const [step, setStep] = useState(0);
  const [errors, setErrors] = useState<WizardErrors>({});
  const [submitting, setSubmitting] = useState(false);
  const [suggestion, setSuggestion] = useState<ModeSuggestion | null>(null);
  const [detecting, setDetecting] = useState(false);
  const [idempotencyKey] = useState(newKey);
  const selectedDocument = useDocument(state.sourceType === "document" ? state.documentId : null);

  function set<K extends keyof WizardState>(key: K, value: WizardState[K]) {
    setState((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: undefined, form: undefined }));
  }

  function next() {
    const found = step === 0 ? validateSource(state) : validateSettings(state);
    if (
      step === 0 &&
      state.sourceType === "document" &&
      selectedDocument.data?.status !== "ready"
    ) {
      found.documentId ??= "Wait for the document to finish processing, or choose another.";
    }
    setErrors(found);
    if (Object.values(found).some(Boolean)) return;
    setStep((s) => Math.min(s + 1, STEPS.length - 1));
  }

  async function detect() {
    setDetecting(true);
    try {
      setSuggestion(
        await generationApi.detectMode({
          topic: state.topic || undefined,
          description: state.description || undefined,
          document_id:
            state.sourceType === "document" ? (state.documentId ?? undefined) : undefined,
        }),
      );
    } catch {
      setSuggestion(null);
    } finally {
      setDetecting(false);
    }
  }

  async function submit() {
    const found = { ...validateSource(state), ...validateSettings(state) };
    setErrors(found);
    if (Object.values(found).some(Boolean)) return;
    setSubmitting(true);
    try {
      const job = await generationApi.create(toRequest(state), idempotencyKey);
      router.push(`/generations/${job.id}`);
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors({
        form:
          err instanceof ApiError && err.code === "too_many_active_jobs"
            ? err.message
            : (Object.values(fields)[0] ?? errorMessage(err)),
      });
      setSubmitting(false);
    }
  }

  const focusOptions = focusOptionsFor(state);
  const mixTotal = state.difficulty.easy + state.difficulty.medium + state.difficulty.hard;

  return (
    <div className="space-y-6">
      <ol className="flex gap-2 text-sm" aria-label="Progress">
        {STEPS.map((label, index) => {
          const done = index < step;
          const content = (
            <>
              <span
                aria-hidden="true"
                className={cn(
                  "mr-2 inline-flex h-5 w-5 items-center justify-center rounded-full text-xs font-semibold transition-colors",
                  index === step
                    ? "bg-indigo-600 text-white"
                    : done
                      ? "bg-emerald-600 text-white"
                      : "bg-zinc-200 text-zinc-500",
                )}
              >
                {done ? "✓" : index + 1}
              </span>
              {label}
              {done && <span className="sr-only"> (completed, go back to this step)</span>}
            </>
          );
          const base = "flex w-full items-center rounded-lg border px-3 py-2 text-left";
          return (
            <li key={label} aria-current={index === step ? "step" : undefined} className="flex-1">
              {done ? (
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => setStep(index)}
                  className={cn(
                    base,
                    "border-zinc-200 text-zinc-700 transition-all duration-150 hover:border-indigo-300 hover:bg-zinc-50 focus-visible:outline-2 focus-visible:outline-indigo-600",
                  )}
                >
                  {content}
                </button>
              ) : (
                <div
                  className={cn(
                    base,
                    index === step
                      ? "border-indigo-500 bg-indigo-50 font-medium text-indigo-800"
                      : "border-zinc-200 text-zinc-400",
                  )}
                >
                  {content}
                </div>
              )}
            </li>
          );
        })}
      </ol>
      <div className="h-1 overflow-hidden rounded-full bg-zinc-200" aria-hidden="true">
        <div
          className="h-full rounded-full bg-indigo-600 transition-all duration-500 ease-out"
          style={{ width: `${((step + 1) / STEPS.length) * 100}%` }}
        />
      </div>

      <Card key={step} className="animate-fade-in-up space-y-6 p-6">
        {step === 0 && (
          <>
            <Fieldset legend="What should the quiz be based on?">
              <div className="grid gap-3 sm:grid-cols-2">
                <ChoiceCard
                  name="source"
                  checked={state.sourceType === "topic"}
                  onChange={() => set("sourceType", "topic")}
                  title="A topic"
                  description="Describe a subject and we'll write questions about it."
                />
                <ChoiceCard
                  name="source"
                  checked={state.sourceType === "document"}
                  onChange={() => set("sourceType", "document")}
                  title="A document"
                  description="Upload a PDF, DOCX or TXT file and get questions grounded in it."
                />
              </div>
            </Fieldset>

            {state.sourceType === "topic" ? (
              <Field
                id="topic"
                label="Topic"
                required
                error={errors.topic}
                hint="For example: “Python list comprehensions” or “The causes of World War I”."
              >
                <Input
                  id="topic"
                  value={state.topic}
                  maxLength={500}
                  invalid={Boolean(errors.topic)}
                  aria-describedby={describedBy("topic", errors.topic, true)}
                  onChange={(e) => set("topic", e.target.value)}
                />
              </Field>
            ) : (
              <DocumentPicker
                value={state.documentId}
                error={errors.documentId}
                onChange={(id) => set("documentId", id)}
              />
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <Field
                id="title"
                label="Quiz title"
                error={errors.title}
                hint="Optional — we'll suggest one."
              >
                <Input
                  id="title"
                  value={state.title}
                  maxLength={200}
                  aria-describedby={describedBy("title", errors.title, true)}
                  onChange={(e) => set("title", e.target.value)}
                />
              </Field>
              <Field id="subject" label="Subject" hint="Optional, e.g. Biology.">
                <Input
                  id="subject"
                  value={state.subject}
                  maxLength={120}
                  aria-describedby="subject-hint"
                  onChange={(e) => set("subject", e.target.value)}
                />
              </Field>
              <Field id="audience" label="Audience" hint="Optional, e.g. first-year students.">
                <Input
                  id="audience"
                  value={state.audience}
                  maxLength={120}
                  aria-describedby="audience-hint"
                  onChange={(e) => set("audience", e.target.value)}
                />
              </Field>
            </div>
            <Field
              id="description"
              label="Description or learning goals"
              error={errors.description}
              hint="Optional context to focus the questions."
            >
              <Textarea
                id="description"
                rows={3}
                value={state.description}
                maxLength={2000}
                aria-describedby={describedBy("description", errors.description, true)}
                onChange={(e) => set("description", e.target.value)}
              />
            </Field>
          </>
        )}

        {step === 1 && (
          <>
            <Fieldset
              legend="Quiz mode"
              hint="Technical quizzes can include code and query questions; non-technical quizzes focus on concepts, definitions and scenarios."
            >
              <div className="grid gap-3 sm:grid-cols-3">
                {(["auto", "technical", "non_technical"] as QuizMode[]).map((mode) => (
                  <ChoiceCard
                    key={mode}
                    name="mode"
                    checked={state.mode === mode}
                    onChange={() => {
                      set("mode", mode);
                      set("focusAreas", []);
                    }}
                    title={MODE_LABELS[mode]}
                    description={
                      mode === "auto" ? "We'll decide from your topic or document." : undefined
                    }
                  />
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Button variant="secondary" size="sm" onClick={detect} loading={detecting}>
                  Suggest a mode
                </Button>
                {suggestion && (
                  <span className="text-sm text-zinc-700" aria-live="polite">
                    Looks <strong>{MODE_LABELS[suggestion.mode].toLowerCase()}</strong>
                    {suggestion.matched_terms.length > 0 &&
                      ` (${suggestion.matched_terms.slice(0, 4).join(", ")})`}
                    .{" "}
                    <button
                      type="button"
                      className="font-medium text-indigo-700 underline"
                      onClick={() => {
                        set("mode", suggestion.mode);
                        set("focusAreas", []);
                      }}
                    >
                      Use it
                    </button>
                  </span>
                )}
              </div>
            </Fieldset>

            {state.mode !== "non_technical" && (
              <div className="grid gap-4 sm:grid-cols-3">
                <Field id="language" label="Programming language" hint="Optional.">
                  <Input
                    id="language"
                    value={state.programmingLanguage}
                    maxLength={40}
                    aria-describedby="language-hint"
                    onChange={(e) => set("programmingLanguage", e.target.value)}
                  />
                </Field>
                <Field id="framework" label="Framework / tool" hint="Optional.">
                  <Input
                    id="framework"
                    value={state.framework}
                    maxLength={60}
                    aria-describedby="framework-hint"
                    onChange={(e) => set("framework", e.target.value)}
                  />
                </Field>
                <Field id="skill" label="Skill level">
                  <Select
                    id="skill"
                    value={state.skillLevel}
                    onChange={(e) => set("skillLevel", e.target.value as WizardState["skillLevel"])}
                  >
                    <option value="">Not specified</option>
                    <option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced</option>
                  </Select>
                </Field>
              </div>
            )}

            <Field
              id="count"
              label="Number of questions"
              required
              error={errors.questionCount}
              hint={`Between ${MIN_QUESTIONS} and ${MAX_QUESTIONS}.`}
            >
              <div className="flex items-center gap-4">
                <Input
                  id="count"
                  type="number"
                  min={MIN_QUESTIONS}
                  max={MAX_QUESTIONS}
                  className="max-w-24"
                  value={Number.isNaN(state.questionCount) ? "" : state.questionCount}
                  invalid={Boolean(errors.questionCount)}
                  aria-describedby={describedBy("count", errors.questionCount, true)}
                  onChange={(e) => set("questionCount", e.target.valueAsNumber)}
                />
                <input
                  type="range"
                  min={MIN_QUESTIONS}
                  max={MAX_QUESTIONS}
                  step={1}
                  aria-label="Question count slider"
                  className="h-2 flex-1 cursor-pointer accent-indigo-600"
                  value={
                    Number.isNaN(state.questionCount)
                      ? MIN_QUESTIONS
                      : Math.max(MIN_QUESTIONS, Math.min(MAX_QUESTIONS, state.questionCount))
                  }
                  onChange={(e) => set("questionCount", e.target.valueAsNumber)}
                />
              </div>
            </Field>

            <Fieldset legend="Question types" error={errors.questionTypes}>
              <div className="grid gap-2 sm:grid-cols-2">
                {ALL_TYPES.map((type) => (
                  <ChoiceCard
                    key={type}
                    type="checkbox"
                    name="types"
                    checked={state.questionTypes.includes(type)}
                    onChange={() => set("questionTypes", toggle(state.questionTypes, type))}
                    title={QUESTION_TYPE_LABELS[type]}
                    description={
                      type === "short_answer"
                        ? "Not auto-graded; you review these yourself."
                        : undefined
                    }
                  />
                ))}
              </div>
            </Fieldset>

            <Fieldset
              legend="Difficulty mix"
              error={errors.difficulty}
              hint="Easy questions check recall of key facts, medium ones ask you to apply or compare ideas, and hard ones need multi-step reasoning or edge cases. Percentages must add up to 100."
            >
              <div className="flex flex-wrap gap-2">
                {DIFFICULTY_PRESETS.map((preset) => (
                  <Button
                    key={preset.id}
                    size="sm"
                    variant="secondary"
                    aria-pressed={JSON.stringify(preset.mix) === JSON.stringify(state.difficulty)}
                    onClick={() => set("difficulty", { ...preset.mix })}
                  >
                    {preset.label}
                  </Button>
                ))}
              </div>
              <div className="grid max-w-md grid-cols-3 gap-3">
                {(["easy", "medium", "hard"] as const).map((level) => (
                  <Field key={level} id={`mix-${level}`} label={`${DIFFICULTY_LABELS[level]} %`}>
                    <Input
                      id={`mix-${level}`}
                      type="number"
                      min={0}
                      max={100}
                      value={Number.isNaN(state.difficulty[level]) ? "" : state.difficulty[level]}
                      invalid={Boolean(errors.difficulty)}
                      onChange={(e) =>
                        set("difficulty", { ...state.difficulty, [level]: e.target.valueAsNumber })
                      }
                    />
                  </Field>
                ))}
              </div>
              <p className={cn("text-xs", mixTotal === 100 ? "text-zinc-500" : "text-amber-700")}>
                Total: {Number.isNaN(mixTotal) ? "—" : mixTotal}%
              </p>
            </Fieldset>

            <Fieldset
              legend="Focus areas"
              error={errors.focusAreas}
              hint={
                state.mode === "auto"
                  ? "Pick a mode above to choose focus areas; otherwise we'll choose a sensible mix."
                  : "Optional — leave empty for a balanced mix."
              }
            >
              {focusOptions.length > 0 && (
                <div className="grid gap-2 sm:grid-cols-2">
                  {focusOptions.map((focus: Variant) => (
                    <ChoiceCard
                      key={focus}
                      type="checkbox"
                      name="focus"
                      checked={state.focusAreas.includes(focus)}
                      onChange={() => set("focusAreas", toggle(state.focusAreas, focus))}
                      title={VARIANT_LABELS[focus]}
                      description={
                        focus === "programming_problem"
                          ? "Requires the short answer type."
                          : undefined
                      }
                    />
                  ))}
                </div>
              )}
            </Fieldset>

            <Field
              id="instructions"
              label="Additional instructions"
              error={errors.instructions}
              hint="Optional, e.g. “Avoid trick questions” or “Focus on chapter 2”."
            >
              <Textarea
                id="instructions"
                rows={3}
                value={state.instructions}
                maxLength={1000}
                aria-describedby={describedBy("instructions", errors.instructions, true)}
                onChange={(e) => set("instructions", e.target.value)}
              />
            </Field>
          </>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-zinc-900">Review and generate</h2>
            <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
              <Summary
                label="Source"
                value={
                  state.sourceType === "topic"
                    ? state.topic
                    : (selectedDocument.data?.filename ?? "Document")
                }
              />
              <Summary label="Title" value={state.title || "Suggested automatically"} />
              <Summary label="Mode" value={MODE_LABELS[state.mode]} />
              <Summary label="Questions" value={String(state.questionCount)} />
              <Summary
                label="Types"
                value={state.questionTypes.map((t) => QUESTION_TYPE_LABELS[t]).join(", ")}
              />
              <Summary
                label="Difficulty"
                value={`${state.difficulty.easy}% easy · ${state.difficulty.medium}% medium · ${state.difficulty.hard}% hard`}
              />
              {state.focusAreas.length > 0 && (
                <Summary
                  label="Focus"
                  value={state.focusAreas.map((f) => VARIANT_LABELS[f]).join(", ")}
                />
              )}
            </dl>
            <Alert tone="info">
              Questions are written by AI and can contain mistakes. You&apos;ll be able to review
              and edit every question before publishing.
            </Alert>
          </div>
        )}

        {errors.form && (
          <Alert tone="error" title="We couldn't start generation">
            {errors.form}
          </Alert>
        )}

        <div className="flex flex-wrap justify-between gap-2 border-t border-zinc-100 pt-4">
          {step > 0 ? (
            <Button variant="secondary" onClick={() => setStep((s) => s - 1)} disabled={submitting}>
              Back
            </Button>
          ) : (
            <ButtonLink href="/quizzes" variant="ghost">
              Cancel
            </ButtonLink>
          )}
          {step < STEPS.length - 1 ? (
            <Button onClick={next}>Continue</Button>
          ) : (
            <Button onClick={submit} loading={submitting}>
              Generate quiz
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
}

function Summary({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-zinc-500">{label}</dt>
      <dd className="font-medium break-words text-zinc-900">{value}</dd>
    </div>
  );
}
