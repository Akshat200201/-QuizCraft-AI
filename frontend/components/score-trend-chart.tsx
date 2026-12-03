"use client";

import { useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";

import { useTheme } from "@/components/theme";
import { Button } from "@/components/ui/button";
import type { TrendPoint } from "@/lib/api/types";
import { formatPercent } from "@/lib/labels";
import { formatDate, formatDateTime } from "@/lib/utils";

// Single series: one hue, no legend (the heading names it). Ink/grid are recessive greys.
// Dark mode uses its own validated steps (contrast >= 3:1 on the dark surface), not a flip.
const CHART_COLORS = {
  light: { series: "#4f46e5", grid: "#e4e4e7", axis: "#71717a", surface: "#ffffff" },
  dark: { series: "#818cf8", grid: "#303036", axis: "#a1a1aa", surface: "#141418" },
} as const;

interface Row extends TrendPoint {
  n: number;
}

function TrendTooltip({ active, payload }: TooltipContentProps<ValueType, NameType>) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload as Row;
  return (
    <div className="rounded-lg border border-zinc-200 bg-surface px-3 py-2 text-xs shadow-md">
      <p className="font-semibold text-zinc-900">{formatPercent(row.percentage)}</p>
      <p className="max-w-56 truncate text-zinc-700">{row.quiz_title}</p>
      <p className="text-zinc-500">{formatDateTime(row.submitted_at)}</p>
    </div>
  );
}

export function ScoreTrendChart({
  points,
  title = "Score trend",
}: {
  points: TrendPoint[];
  title?: string;
}) {
  const [showTable, setShowTable] = useState(false);
  const { resolved } = useTheme();
  const { series: SERIES, grid: GRID, axis: AXIS_INK, surface } = CHART_COLORS[resolved];
  const rows: Row[] = points.map((p, i) => ({ ...p, n: i + 1 }));

  return (
    <section aria-labelledby="trend-title" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 id="trend-title" className="font-semibold text-zinc-900">
          {title}
        </h2>
        <Button
          size="sm"
          variant="ghost"
          aria-pressed={showTable}
          onClick={() => setShowTable((v) => !v)}
        >
          {showTable ? "Show chart" : "Show table"}
        </Button>
      </div>
      {points.length < 2 && !showTable ? (
        <p className="text-sm text-zinc-600">Complete at least two quizzes to see a trend.</p>
      ) : showTable ? (
        <div className="max-h-72 overflow-auto">
          <table className="w-full text-sm">
            <caption className="sr-only">{title}</caption>
            <thead>
              <tr className="text-left text-xs text-zinc-500">
                <th scope="col" className="py-1 font-medium">
                  Submitted
                </th>
                <th scope="col" className="py-1 font-medium">
                  Quiz
                </th>
                <th scope="col" className="py-1 text-right font-medium">
                  Score
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100">
              {rows.map((r) => (
                <tr key={r.attempt_id} className="transition-colors hover:bg-zinc-50">
                  <td className="py-1.5 text-zinc-700">{formatDateTime(r.submitted_at)}</td>
                  <td className="py-1.5 text-zinc-900">{r.quiz_title}</td>
                  <td className="py-1.5 text-right text-zinc-900">{formatPercent(r.percentage)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div
          className="animate-fade-in h-64"
          role="img"
          aria-label={`${title}: ${rows.length} attempts, latest ${formatPercent(rows.at(-1)?.percentage)}. Use “Show table” for values.`}
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 4, left: -12 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis
                dataKey="n"
                tickFormatter={(n: number) => formatDate(rows[n - 1]?.submitted_at ?? "")}
                tick={{ fill: AXIS_INK, fontSize: 12 }}
                tickLine={false}
                axisLine={{ stroke: GRID }}
                minTickGap={24}
              />
              <YAxis
                domain={[0, 100]}
                ticks={[0, 25, 50, 75, 100]}
                tickFormatter={(v: number) => `${v}%`}
                tick={{ fill: AXIS_INK, fontSize: 12 }}
                tickLine={false}
                axisLine={false}
              />
              <Tooltip
                content={TrendTooltip}
                cursor={{ stroke: AXIS_INK, strokeDasharray: "3 3" }}
              />
              <Line
                type="monotone"
                dataKey="percentage"
                stroke={SERIES}
                strokeWidth={2}
                dot={{ r: 4, fill: SERIES, stroke: surface, strokeWidth: 2 }}
                activeDot={{ r: 6, fill: SERIES, stroke: surface, strokeWidth: 2 }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
