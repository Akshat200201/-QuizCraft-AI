/** Small decorative 20px icons (always aria-hidden; meaning is carried by adjacent text). */
const PATHS = {
  quiz: "M4 3.5A1.5 1.5 0 0 1 5.5 2h9A1.5 1.5 0 0 1 16 3.5v13a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 4 16.5v-13ZM7 6a.75.75 0 0 0 0 1.5h6A.75.75 0 0 0 13 6H7Zm0 3.25a.75.75 0 0 0 0 1.5h6a.75.75 0 0 0 0-1.5H7Zm0 3.25a.75.75 0 0 0 0 1.5h3.5a.75.75 0 0 0 0-1.5H7Z",
  check:
    "M10 18a8 8 0 1 0 0-16 8 8 0 0 0 0 16Zm3.86-9.86a.75.75 0 0 0-1.22-.88l-3.24 4.5-1.6-1.6a.75.75 0 0 0-1.06 1.06l2.22 2.22a.75.75 0 0 0 1.14-.09l3.76-5.21Z",
  trend:
    "M12.58 5.25a.75.75 0 0 1 .75-.75h3.92a.75.75 0 0 1 .75.75v3.92a.75.75 0 0 1-1.5 0V7.06l-4.72 4.72a.75.75 0 0 1-1.06 0L8.5 9.56l-4.97 4.97a.75.75 0 0 1-1.06-1.06l5.5-5.5a.75.75 0 0 1 1.06 0l2.22 2.22 4.19-4.19h-2.11a.75.75 0 0 1-.75-.75Z",
  trophy:
    "M5 2.75A.75.75 0 0 1 5.75 2h8.5a.75.75 0 0 1 .75.75V3h1.25a.75.75 0 0 1 .75.75V5a3.5 3.5 0 0 1-3.06 3.47 5 5 0 0 1-3.19 2.97V14h2.5a.75.75 0 0 1 .75.75v2.5a.75.75 0 0 1-.75.75h-6.5a.75.75 0 0 1-.75-.75v-2.5a.75.75 0 0 1 .75-.75h2.5v-2.56A5 5 0 0 1 6.06 8.47 3.5 3.5 0 0 1 3 5V3.75A.75.75 0 0 1 3.75 3H5v-.25ZM5 4.5h-.5V5a2 2 0 0 0 .64 1.47A5 5 0 0 1 5 5.5v-1Zm10 1a5 5 0 0 1-.14 1.97A2 2 0 0 0 15.5 5v-.5H15v1Z",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, className = "h-4 w-4" }: { name: IconName; className?: string }) {
  return (
    <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true" className={className}>
      <path fillRule="evenodd" clipRule="evenodd" d={PATHS[name]} />
    </svg>
  );
}
