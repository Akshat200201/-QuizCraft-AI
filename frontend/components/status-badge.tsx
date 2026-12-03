type BadgeState = "ok" | "unavailable" | "checking";

const STYLES: Record<BadgeState, string> = {
  ok: "bg-emerald-50 text-emerald-800 ring-emerald-600/30",
  unavailable: "bg-red-50 text-red-800 ring-red-600/30",
  checking: "bg-zinc-100 text-zinc-700 ring-zinc-500/30",
};

const LABELS: Record<BadgeState, string> = {
  ok: "Operational",
  unavailable: "Unavailable",
  checking: "Checking…",
};

// Icons accompany colour so state is never conveyed by colour alone (BRD §15).
const ICONS: Record<BadgeState, string> = { ok: "✓", unavailable: "✕", checking: "…" };

export function StatusBadge({ label, state }: { label: string; state: BadgeState }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3">
      <span className="text-sm font-medium text-zinc-900">{label}</span>
      <span
        className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STYLES[state]}`}
      >
        <span aria-hidden="true">{ICONS[state]}</span>
        {LABELS[state]}
      </span>
    </div>
  );
}
