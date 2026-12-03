/**
 * Read-only code display. Uses fixed dark colours (not palette classes) so it looks the
 * same in both themes — the dark palette remap would otherwise invert it.
 * Code is rendered as text (never executed or injected
 * as HTML) — React escapes it.
 */
export function CodeBlock({ code, language }: { code: string; language?: string | null }) {
  return (
    <figure className="overflow-hidden rounded-lg border border-[#27272a] bg-[#09090b]">
      {language && (
        <figcaption className="border-b border-[#27272a] px-3 py-1 text-xs font-medium text-[#a1a1aa]">
          {language}
        </figcaption>
      )}
      <pre className="overflow-x-auto p-3 text-sm leading-relaxed text-[#f4f4f5]" tabIndex={0}>
        <code>{code}</code>
      </pre>
    </figure>
  );
}
