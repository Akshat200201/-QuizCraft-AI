import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { StatusBadge } from "@/components/status-badge";

describe("StatusBadge", () => {
  it("conveys state with text, not colour alone", () => {
    render(<StatusBadge label="Database" state="unavailable" />);
    expect(screen.getByText("Database")).toBeDefined();
    expect(screen.getByText("Unavailable")).toBeDefined();
  });

  it("shows operational label", () => {
    render(<StatusBadge label="API" state="ok" />);
    expect(screen.getByText("Operational")).toBeDefined();
  });
});
