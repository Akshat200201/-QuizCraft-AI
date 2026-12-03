import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CodeBlock } from "@/components/code-block";
import { OptionList, SourceRef } from "@/features/quizzes/question-view";

describe("CodeBlock", () => {
  it("renders code as inert text", () => {
    const { container } = render(
      <CodeBlock code={'<img src=x onerror="alert(1)">'} language="html" />,
    );
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText('<img src=x onerror="alert(1)">')).toBeTruthy();
    expect(screen.getByText("html")).toBeTruthy();
  });
});

describe("OptionList", () => {
  it("marks correct and chosen options with text, not colour alone", () => {
    render(
      <OptionList
        options={[
          { id: "a", text: "Mercury" },
          { id: "b", text: "Venus" },
        ]}
        correctIds={["a"]}
        chosenIds={["b"]}
      />,
    );
    expect(screen.getByText("✓ Correct")).toBeTruthy();
    expect(screen.getByText("Your answer")).toBeTruthy();
  });
});

describe("SourceRef", () => {
  it("never shows an unverified excerpt", () => {
    render(
      <SourceRef
        reference={{
          status: "unavailable",
          section_index: null,
          page: null,
          heading: null,
          excerpt: "made up",
        }}
      />,
    );
    expect(screen.queryByText(/made up/)).toBeNull();
    expect(screen.getByText(/Source reference unavailable/)).toBeTruthy();
  });
});
