"use client";

import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { Field, Input, Select, Textarea, describedBy } from "@/components/ui/form";
import {
  EMPTY_DRAFT,
  draftToInput,
  hasOptions,
  validateDraft,
  type DraftErrors,
  type QuestionDraft,
} from "@/features/quizzes/question-form-state";
import { errorMessage, fieldErrors } from "@/lib/api/client";
import type { Difficulty, QuestionInput, QuestionType, Variant } from "@/lib/api/types";
import { DIFFICULTY_LABELS, QUESTION_TYPE_SHORT, VARIANT_LABELS } from "@/lib/labels";

const MAX_OPTIONS = 8;

export function QuestionEditor({
  initial = EMPTY_DRAFT,
  submitLabel = "Save question",
  onSubmit,
  onCancel,
}: {
  initial?: QuestionDraft;
  submitLabel?: string;
  onSubmit: (input: QuestionInput) => Promise<void>;
  onCancel: () => void;
}) {
  const uid = useId();
  const id = (name: string) => `${uid}-${name}`;
  const [draft, setDraft] = useState<QuestionDraft>(initial);
  const [errors, setErrors] = useState<DraftErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  function set<K extends keyof QuestionDraft>(key: K, value: QuestionDraft[K]) {
    setDraft((d) => ({ ...d, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  async function save() {
    const found = validateDraft(draft);
    setErrors(found);
    setFormError(null);
    if (Object.values(found).some(Boolean)) return;
    setSaving(true);
    try {
      await onSubmit(draftToInput(draft));
    } catch (err) {
      const fields = fieldErrors(err);
      setFormError(Object.values(fields)[0] ?? errorMessage(err));
      setSaving(false);
    }
  }

  const multi = draft.question_type === "multiple_select";

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-4">
        <Field id={id("type")} label="Type">
          <Select
            id={id("type")}
            value={draft.question_type}
            onChange={(e) => {
              const type = e.target.value as QuestionType;
              set("question_type", type);
              if (type === "single_choice") set("correct", draft.correct.slice(0, 1));
            }}
          >
            {(Object.keys(QUESTION_TYPE_SHORT) as QuestionType[]).map((t) => (
              <option key={t} value={t}>
                {QUESTION_TYPE_SHORT[t]}
              </option>
            ))}
          </Select>
        </Field>
        <Field id={id("difficulty")} label="Difficulty">
          <Select
            id={id("difficulty")}
            value={draft.difficulty}
            onChange={(e) => set("difficulty", e.target.value as Difficulty)}
          >
            {(Object.keys(DIFFICULTY_LABELS) as Difficulty[]).map((d) => (
              <option key={d} value={d}>
                {DIFFICULTY_LABELS[d]}
              </option>
            ))}
          </Select>
        </Field>
        <Field id={id("variant")} label="Style">
          <Select
            id={id("variant")}
            value={draft.variant}
            onChange={(e) => set("variant", e.target.value as Variant)}
          >
            {(Object.keys(VARIANT_LABELS) as Variant[]).map((v) => (
              <option key={v} value={v}>
                {VARIANT_LABELS[v]}
              </option>
            ))}
          </Select>
        </Field>
        <Field id={id("marks")} label="Marks" error={errors.marks}>
          <Input
            id={id("marks")}
            type="number"
            min={1}
            max={10}
            value={Number.isNaN(draft.marks) ? "" : draft.marks}
            invalid={Boolean(errors.marks)}
            aria-describedby={describedBy(id("marks"), errors.marks)}
            onChange={(e) => set("marks", e.target.valueAsNumber)}
          />
        </Field>
      </div>

      <Field id={id("prompt")} label="Question" required error={errors.prompt}>
        <Textarea
          id={id("prompt")}
          rows={2}
          maxLength={4000}
          value={draft.prompt}
          invalid={Boolean(errors.prompt)}
          aria-describedby={describedBy(id("prompt"), errors.prompt)}
          onChange={(e) => set("prompt", e.target.value)}
        />
      </Field>
      <Field
        id={id("context")}
        label="Scenario / context"
        hint="Optional text shown above the question."
      >
        <Textarea
          id={id("context")}
          rows={2}
          maxLength={6000}
          value={draft.context}
          aria-describedby={`${id("context")}-hint`}
          onChange={(e) => set("context", e.target.value)}
        />
      </Field>
      <div className="grid gap-4 sm:grid-cols-4">
        <Field id={id("lang")} label="Code language">
          <Input
            id={id("lang")}
            maxLength={40}
            value={draft.code_language}
            onChange={(e) => set("code_language", e.target.value)}
          />
        </Field>
        <Field
          id={id("code")}
          label="Code snippet"
          className="sm:col-span-3"
          error={errors.code_snippet}
          hint="Optional. Shown as read-only code; it is never executed."
        >
          <Textarea
            id={id("code")}
            rows={4}
            maxLength={8000}
            className="font-mono"
            spellCheck={false}
            value={draft.code_snippet}
            invalid={Boolean(errors.code_snippet)}
            aria-describedby={describedBy(id("code"), errors.code_snippet, true)}
            onChange={(e) => set("code_snippet", e.target.value)}
          />
        </Field>
      </div>

      {hasOptions(draft.question_type) && (
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-zinc-900">
            Answer options{" "}
            <span className="font-normal text-zinc-500">
              ({multi ? "tick every correct option" : "select the correct option"})
            </span>
          </legend>
          {draft.options.map((text, index) => (
            <div key={index} className="flex items-center gap-2">
              <input
                type={multi ? "checkbox" : "radio"}
                name={id("correct")}
                aria-label={`Option ${index + 1} is correct`}
                className="h-4 w-4 accent-emerald-600"
                checked={draft.correct.includes(index)}
                onChange={() =>
                  set(
                    "correct",
                    multi
                      ? draft.correct.includes(index)
                        ? draft.correct.filter((i) => i !== index)
                        : [...draft.correct, index]
                      : [index],
                  )
                }
              />
              <Input
                aria-label={`Option ${index + 1}`}
                value={text}
                maxLength={1000}
                invalid={Boolean(errors.options)}
                onChange={(e) =>
                  set(
                    "options",
                    draft.options.map((o, i) => (i === index ? e.target.value : o)),
                  )
                }
              />
              <Button
                variant="ghost"
                size="sm"
                aria-label={`Remove option ${index + 1}`}
                disabled={draft.options.length <= 2}
                onClick={() => {
                  set(
                    "options",
                    draft.options.filter((_, i) => i !== index),
                  );
                  set(
                    "correct",
                    draft.correct.filter((i) => i !== index).map((i) => (i > index ? i - 1 : i)),
                  );
                }}
              >
                ✕
              </Button>
            </div>
          ))}
          {draft.options.length < MAX_OPTIONS && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => set("options", [...draft.options, ""])}
            >
              + Add option
            </Button>
          )}
          {(errors.options || errors.correct) && (
            <p role="alert" className="text-xs font-medium text-red-700">
              {errors.options ?? errors.correct}
            </p>
          )}
        </fieldset>
      )}

      {draft.question_type === "true_false" && (
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-zinc-900">Correct answer</legend>
          <div className="flex gap-4">
            {[true, false].map((value) => (
              <label key={String(value)} className="flex items-center gap-2 text-sm">
                <input
                  type="radio"
                  name={id("tf")}
                  className="h-4 w-4 accent-emerald-600"
                  checked={draft.correct_boolean === value}
                  onChange={() => set("correct_boolean", value)}
                />
                {value ? "True" : "False"}
              </label>
            ))}
          </div>
          {errors.correct_boolean && (
            <p role="alert" className="text-xs font-medium text-red-700">
              {errors.correct_boolean}
            </p>
          )}
        </fieldset>
      )}

      {draft.question_type === "short_answer" && (
        <>
          <Field id={id("model")} label="Model answer" required error={errors.model_answer}>
            <Textarea
              id={id("model")}
              rows={3}
              maxLength={6000}
              value={draft.model_answer}
              invalid={Boolean(errors.model_answer)}
              aria-describedby={describedBy(id("model"), errors.model_answer)}
              onChange={(e) => set("model_answer", e.target.value)}
            />
          </Field>
          <Field id={id("rubric")} label="Rubric" hint="One criterion per line (up to 10).">
            <Textarea
              id={id("rubric")}
              rows={3}
              value={draft.rubric}
              aria-describedby={`${id("rubric")}-hint`}
              onChange={(e) => set("rubric", e.target.value)}
            />
          </Field>
        </>
      )}

      <Field
        id={id("explanation")}
        label="Explanation"
        required={draft.question_type !== "short_answer"}
        error={errors.explanation}
      >
        <Textarea
          id={id("explanation")}
          rows={3}
          maxLength={6000}
          value={draft.explanation}
          invalid={Boolean(errors.explanation)}
          aria-describedby={describedBy(id("explanation"), errors.explanation)}
          onChange={(e) => set("explanation", e.target.value)}
        />
      </Field>

      {formError && <Alert tone="error">{formError}</Alert>}
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button onClick={save} loading={saving}>
          {submitLabel}
        </Button>
      </div>
    </div>
  );
}
