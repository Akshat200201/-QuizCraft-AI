"use client";

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { cn } from "@/lib/utils";

export type ThemePreference = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";

export const THEME_STORAGE_KEY = "qc-theme";

/**
 * Runs before first paint (inlined in <head>) so the page never flashes the wrong
 * theme. Kept tiny and dependency-free; mirrors `resolve()` below.
 */
export const THEME_INIT_SCRIPT = `(function(){try{var p=localStorage.getItem("${THEME_STORAGE_KEY}");var d=p==="dark"||((p===null||p==="system")&&window.matchMedia("(prefers-color-scheme: dark)").matches);document.documentElement.classList.toggle("dark",d);}catch(e){}})();`;

interface ThemeContextValue {
  preference: ThemePreference;
  resolved: ResolvedTheme;
  setPreference: (preference: ThemePreference) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

const MEDIA = "(prefers-color-scheme: dark)";

function systemPrefersDark(): boolean {
  return window.matchMedia(MEDIA).matches;
}

function readPreference(): ThemePreference {
  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    return stored === "light" || stored === "dark" ? stored : "system";
  } catch {
    return "system";
  }
}

function resolve(preference: ThemePreference): ResolvedTheme {
  if (preference !== "system") return preference;
  return systemPrefersDark() ? "dark" : "light";
}

function apply(resolved: ResolvedTheme, animate: boolean) {
  const root = document.documentElement;
  if (animate) {
    root.classList.add("theme-transition");
    window.setTimeout(() => root.classList.remove("theme-transition"), 250);
  }
  root.classList.toggle("dark", resolved === "dark");
}

/*
 * The theme lives outside React (localStorage + the OS setting), so it is read with
 * useSyncExternalStore. The <html> class is only touched when something actually changes
 * (user choice, OS switch, another tab); the initial class comes from THEME_INIT_SCRIPT,
 * so hydration never flashes the wrong theme.
 */
const listeners = new Set<() => void>();

function notify() {
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  const media = window.matchMedia(MEDIA);
  const onSystemChange = () => {
    apply(resolve(readPreference()), true);
    listener();
  };
  const onStorage = (event: StorageEvent) => {
    if (event.key !== THEME_STORAGE_KEY && event.key !== null) return;
    apply(resolve(readPreference()), true);
    listener();
  };
  media.addEventListener("change", onSystemChange);
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    media.removeEventListener("change", onSystemChange);
    window.removeEventListener("storage", onStorage);
  };
}

// Snapshots are strings so React can compare them by value.
const getSnapshot = () => `${readPreference()}:${systemPrefersDark() ? "dark" : "light"}`;
const getServerSnapshot = () => "system:light";

export function setThemePreference(next: ThemePreference) {
  try {
    if (next === "system") localStorage.removeItem(THEME_STORAGE_KEY);
    else localStorage.setItem(THEME_STORAGE_KEY, next);
  } catch {
    // Storage unavailable (private mode): the theme still applies for this page view.
  }
  apply(resolve(next), true);
  notify();
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const snapshot = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const [preference, system] = snapshot.split(":") as [ThemePreference, ResolvedTheme];
  const resolved: ResolvedTheme = preference === "system" ? system : preference;
  const setPreference = useCallback((next: ThemePreference) => setThemePreference(next), []);
  const value = useMemo(
    () => ({ preference, resolved, setPreference }),
    [preference, resolved, setPreference],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) throw new Error("useTheme must be used inside ThemeProvider");
  return context;
}

const ICONS: Record<ThemePreference, ReactNode> = {
  light: (
    <svg viewBox="0 0 20 20" fill="currentColor" className="h-4 w-4" aria-hidden="true">
      <path d="M10 2a.75.75 0 0 1 .75.75v1.5a.75.75 0 0 1-1.5 0v-1.5A.75.75 0 0 1 10 2Zm0 13a.75.75 0 0 1 .75.75v1.5a.75.75 0 0 1-1.5 0v-1.5A.75.75 0 0 1 10 15Zm0-9a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm-8 4a.75.75 0 0 1 .75-.75h1.5a.75.75 0 0 1 0 1.5h-1.5A.75.75 0 0 1 2 10Zm13 0a.75.75 0 0 1 .75-.75h1.5a.75.75 0 0 1 0 1.5h-1.5A.75.75 0 0 1 15 10ZM4.34 4.34a.75.75 0 0 1 1.06 0l1.06 1.06a.75.75 0 1 1-1.06 1.06L4.34 5.4a.75.75 0 0 1 0-1.06Zm9.2 9.2a.75.75 0 0 1 1.06 0l1.06 1.06a.75.75 0 1 1-1.06 1.06l-1.06-1.06a.75.75 0 0 1 0-1.06Zm2.12-9.2a.75.75 0 0 1 0 1.06l-1.06 1.06a.75.75 0 1 1-1.06-1.06l1.06-1.06a.75.75 0 0 1 1.06 0Zm-9.2 9.2a.75.75 0 0 1 0 1.06l-1.06 1.06a.75.75 0 1 1-1.06-1.06l1.06-1.06a.75.75 0 0 1 1.06 0Z" />
    </svg>
  ),
  dark: (
    <svg viewBox="0 0 20 20" fill="currentColor" className="h-4 w-4" aria-hidden="true">
      <path d="M7.46 2.24a.75.75 0 0 1 .16.82 6 6 0 0 0 7.32 7.95.75.75 0 0 1 .92 1A7.5 7.5 0 1 1 6.64 2.08a.75.75 0 0 1 .82.16Z" />
    </svg>
  ),
  system: (
    <svg viewBox="0 0 20 20" fill="currentColor" className="h-4 w-4" aria-hidden="true">
      <path
        fillRule="evenodd"
        d="M2 4.25A2.25 2.25 0 0 1 4.25 2h11.5A2.25 2.25 0 0 1 18 4.25v8.5A2.25 2.25 0 0 1 15.75 15h-3.1l.4 1.5h1.2a.75.75 0 0 1 0 1.5h-8.5a.75.75 0 0 1 0-1.5h1.2l.4-1.5h-3.1A2.25 2.25 0 0 1 2 12.75v-8.5Zm2.25-.75a.75.75 0 0 0-.75.75v7.5h13v-7.5a.75.75 0 0 0-.75-.75H4.25Z"
        clipRule="evenodd"
      />
    </svg>
  ),
};

const LABELS: Record<ThemePreference, string> = { light: "Light", dark: "Dark", system: "System" };

/** Segmented Light / Dark / System control (a radio group for assistive tech). */
export function ThemeToggle({ className }: { className?: string }) {
  const { preference, setPreference } = useTheme();
  return (
    <div
      role="radiogroup"
      aria-label="Colour theme"
      className={cn(
        "inline-flex items-center gap-0.5 rounded-lg bg-zinc-100 p-0.5 ring-1 ring-zinc-200 ring-inset",
        className,
      )}
    >
      {(Object.keys(LABELS) as ThemePreference[]).map((option) => {
        const active = preference === option;
        return (
          <button
            key={option}
            type="button"
            role="radio"
            aria-checked={active}
            title={`${LABELS[option]} theme`}
            onClick={() => setPreference(option)}
            className={cn(
              "inline-flex h-7 w-7 items-center justify-center rounded-md transition-all duration-150",
              "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-indigo-600",
              active
                ? "bg-surface text-indigo-700 shadow-sm"
                : "text-zinc-500 hover:bg-zinc-200 hover:text-zinc-900",
            )}
          >
            {ICONS[option]}
            <span className="sr-only">{LABELS[option]}</span>
          </button>
        );
      })}
    </div>
  );
}
