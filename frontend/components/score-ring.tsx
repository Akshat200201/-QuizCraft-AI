"use client";

import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";

const RADIUS = 34;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

/**
 * Circular score gauge that fills on mount. The percentage is always printed in the
 * centre, so colour is never the only signal.
 */
export function ScoreRing({
  percentage,
  label = "Score",
  className,
}: {
  percentage: number | null;
  label?: string;
  className?: string;
}) {
  const value = percentage === null ? 0 : Math.max(0, Math.min(100, percentage));
  const [shown, setShown] = useState(0);

  useEffect(() => {
    const frame = requestAnimationFrame(() => setShown(value));
    return () => cancelAnimationFrame(frame);
  }, [value]);

  const tone =
    percentage === null
      ? "text-zinc-300"
      : value >= 70
        ? "text-emerald-500"
        : value >= 40
          ? "text-amber-500"
          : "text-red-500";

  return (
    <div className={cn("relative h-20 w-20 shrink-0", className)}>
      <svg viewBox="0 0 80 80" className="h-full w-full -rotate-90" aria-hidden="true">
        <circle
          cx="40"
          cy="40"
          r={RADIUS}
          fill="none"
          strokeWidth="8"
          className="stroke-zinc-200"
        />
        <circle
          cx="40"
          cy="40"
          r={RADIUS}
          fill="none"
          strokeWidth="8"
          strokeLinecap="round"
          stroke="currentColor"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={CIRCUMFERENCE * (1 - shown / 100)}
          className={cn("transition-[stroke-dashoffset] duration-1000 ease-out", tone)}
        />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-lg font-semibold text-zinc-900">
        <span className="sr-only">{label}: </span>
        {percentage === null ? "—" : `${Math.round(value)}%`}
      </span>
    </div>
  );
}
