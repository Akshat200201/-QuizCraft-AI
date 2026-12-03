import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { THEME_STORAGE_KEY, ThemeProvider, ThemeToggle, useTheme } from "@/components/theme";
import { ToastProvider, useToast } from "@/components/ui/toast";

let systemDark = false;

beforeEach(() => {
  systemDark = false;
  localStorage.clear();
  document.documentElement.className = "";
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: systemDark,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function Probe() {
  const { preference, resolved } = useTheme();
  return <p data-testid="probe">{`${preference}/${resolved}`}</p>;
}

function renderTheme() {
  return render(
    <ThemeProvider>
      <ThemeToggle />
      <Probe />
    </ThemeProvider>,
  );
}

describe("theme", () => {
  it("defaults to the system preference", () => {
    systemDark = true;
    renderTheme();
    expect(screen.getByTestId("probe").textContent).toBe("system/dark");
    expect(screen.getByRole("radio", { name: "System" }).getAttribute("aria-checked")).toBe("true");
  });

  it("switches to dark, persists it and sets the class on <html>", () => {
    renderTheme();
    fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(screen.getByTestId("probe").textContent).toBe("dark/dark");

    fireEvent.click(screen.getByRole("radio", { name: "Light" }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
  });

  it("returning to system clears the stored choice", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    renderTheme();
    expect(screen.getByTestId("probe").textContent).toBe("dark/dark");
    fireEvent.click(screen.getByRole("radio", { name: "System" }));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
    expect(screen.getByTestId("probe").textContent).toBe("system/light");
  });
});

function ToastButton() {
  const toast = useToast();
  return (
    <>
      <button onClick={() => toast.success("Saved it")}>ok</button>
      <button onClick={() => toast.error("Broke it")}>bad</button>
    </>
  );
}

describe("toasts", () => {
  it("announces messages and dismisses them after a delay", () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <ToastButton />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByText("ok"));
    fireEvent.click(screen.getByText("bad"));
    expect(screen.getByRole("status").textContent).toContain("Saved it");
    expect(screen.getByRole("alert").textContent).toContain("Broke it");

    act(() => vi.advanceTimersByTime(4100));
    expect(screen.queryByText("Saved it")).toBeNull();
    expect(screen.getByText("Broke it")).toBeTruthy(); // errors stay longer

    fireEvent.click(screen.getByRole("button", { name: "Dismiss notification" }));
    expect(screen.queryByText("Broke it")).toBeNull();
    vi.useRealTimers();
  });
});
