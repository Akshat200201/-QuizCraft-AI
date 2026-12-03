import { describe, expect, it } from "vitest";

import {
  INITIAL_STATE,
  focusOptionsFor,
  toRequest,
  validateSettings,
  validateSource,
} from "@/features/generation/wizard-state";

describe("create-quiz wizard validation", () => {
  it("requires a topic or a document", () => {
    expect(validateSource({ ...INITIAL_STATE, topic: " " }).topic).toBeDefined();
    expect(validateSource({ ...INITIAL_STATE, topic: "Photosynthesis" })).toEqual({});
    expect(validateSource({ ...INITIAL_STATE, sourceType: "document" }).documentId).toBeDefined();
  });

  it("requires the difficulty mix to total 100", () => {
    const errors = validateSettings({
      ...INITIAL_STATE,
      difficulty: { easy: 50, medium: 10, hard: 10 },
    });
    expect(errors.difficulty).toContain("currently 70");
    expect(validateSettings(INITIAL_STATE)).toEqual({});
  });

  it("enforces question count bounds and at least one type", () => {
    expect(validateSettings({ ...INITIAL_STATE, questionCount: 4 }).questionCount).toBeDefined();
    expect(validateSettings({ ...INITIAL_STATE, questionCount: 31 }).questionCount).toBeDefined();
    expect(validateSettings({ ...INITIAL_STATE, questionTypes: [] }).questionTypes).toBeDefined();
  });

  it("requires short answer for programming problems", () => {
    const state = {
      ...INITIAL_STATE,
      mode: "technical" as const,
      focusAreas: ["programming_problem" as const],
    };
    expect(validateSettings(state).focusAreas).toBeDefined();
    expect(
      validateSettings({ ...state, questionTypes: ["short_answer"] }).focusAreas,
    ).toBeUndefined();
  });

  it("offers focus areas by mode and source", () => {
    expect(focusOptionsFor({ mode: "auto", sourceType: "topic" })).toEqual([]);
    expect(focusOptionsFor({ mode: "technical", sourceType: "topic" })).toContain("code_output");
    expect(focusOptionsFor({ mode: "non_technical", sourceType: "topic" })).not.toContain(
      "reading_comprehension",
    );
    expect(focusOptionsFor({ mode: "non_technical", sourceType: "document" })).toContain(
      "reading_comprehension",
    );
  });

  it("builds a clean request without stale document or focus values", () => {
    const request = toRequest({
      ...INITIAL_STATE,
      topic: "  SQL joins ",
      documentId: "stale-id",
      mode: "non_technical",
      focusAreas: ["code_output", "definitions"],
      programmingLanguage: "Python",
    });
    expect(request.topic).toBe("SQL joins");
    expect(request.document_id).toBeNull();
    expect(request.focus_areas).toEqual(["definitions"]);
    expect(request.technical).toBeNull();
    expect(request.title).toBeNull();
  });
});
