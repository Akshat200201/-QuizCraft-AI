import Link from "next/link";
import type { ReactNode } from "react";

import { ThemeToggle } from "@/components/theme";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="relative flex flex-1 flex-col items-center justify-center px-4 py-12">
      <ThemeToggle className="absolute top-4 right-4" />
      <Link
        href="/"
        className="mb-8 flex items-center gap-2 text-xl font-semibold tracking-tight text-zinc-900"
      >
        <span
          aria-hidden="true"
          className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white shadow-sm"
        >
          Q
        </span>
        <span>
          QuizCraft <span className="text-indigo-700">AI</span>
        </span>
      </Link>
      <div className="animate-fade-in-up w-full max-w-sm rounded-xl border border-zinc-200 bg-surface p-6 shadow-sm sm:p-8">
        {children}
      </div>
    </main>
  );
}
