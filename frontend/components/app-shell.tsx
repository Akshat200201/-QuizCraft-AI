"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { ThemeToggle } from "@/components/theme";
import { Button, ButtonLink } from "@/components/ui/button";
import { Alert } from "@/components/ui/feedback";
import { PageLoader } from "@/components/ui/spinner";
import { authApi, useCurrentUser } from "@/features/auth/api";
import { ApiError, clearSessionHint } from "@/lib/api/client";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/quizzes", label: "Quizzes" },
  { href: "/documents", label: "Documents" },
  { href: "/history", label: "History" },
  { href: "/profile", label: "Profile" },
];

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const { data: user, error, isPending, refetch } = useCurrentUser();
  const [signingOut, setSigningOut] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  // Close the mobile menu whenever the route changes.
  const [menuPath, setMenuPath] = useState(pathname);
  if (menuPath !== pathname) {
    setMenuPath(pathname);
    setMenuOpen(false);
  }
  const unauthenticated = error instanceof ApiError && error.status === 401;

  useEffect(() => {
    if (unauthenticated) {
      clearSessionHint();
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [unauthenticated, pathname, router]);

  async function signOut() {
    setSigningOut(true);
    try {
      await authApi.logout();
    } finally {
      clearSessionHint();
      queryClient.clear();
      router.replace("/login");
    }
  }

  if (isPending || unauthenticated) return <PageLoader />;
  if (error || !user) {
    return (
      <main className="mx-auto w-full max-w-xl p-6">
        <Alert
          tone="error"
          title="We couldn't load your account"
          action={<Button onClick={() => refetch()}>Try again</Button>}
        >
          {error instanceof ApiError ? error.message : "Please try again."}
        </Alert>
      </main>
    );
  }

  return (
    <div className="flex min-h-full flex-1 flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-40 border-b border-zinc-200 bg-surface/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center gap-x-6 px-4 py-3">
          <Link
            href="/dashboard"
            className="group flex items-center gap-2 text-lg font-semibold tracking-tight text-zinc-900"
          >
            <span
              aria-hidden="true"
              className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white shadow-sm transition-transform duration-200 group-hover:rotate-6 group-hover:scale-105"
            >
              Q
            </span>
            <span>
              QuizCraft <span className="text-indigo-700">AI</span>
            </span>
          </Link>
          <nav aria-label="Main" className="hidden md:block">
            <NavLinks pathname={pathname} />
          </nav>
          <div className="ml-auto flex items-center gap-2">
            {/* Visibility lives on wrappers: `cn` joins classes without resolving conflicts,
                so a `hidden` passed to a component that sets its own display would lose. */}
            <div className="hidden items-center gap-2 sm:flex">
              <ButtonLink href="/quizzes/new" size="sm">
                Create quiz
              </ButtonLink>
              <ThemeToggle />
            </div>
            <span className="hidden text-sm text-zinc-600 lg:inline">{user.display_name}</span>
            <div className="hidden md:block">
              <Button variant="ghost" size="sm" onClick={signOut} loading={signingOut}>
                Sign out
              </Button>
            </div>
            <button
              type="button"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-zinc-700 transition-colors hover:bg-zinc-100 focus-visible:outline-2 focus-visible:outline-indigo-600 md:hidden"
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              onClick={() => setMenuOpen((open) => !open)}
            >
              <span className="sr-only">{menuOpen ? "Close menu" : "Open menu"}</span>
              <svg viewBox="0 0 20 20" fill="currentColor" className="h-5 w-5" aria-hidden="true">
                {menuOpen ? (
                  <path d="M6.28 5.22a.75.75 0 0 0-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 1 0 1.06 1.06L10 11.06l3.72 3.72a.75.75 0 1 0 1.06-1.06L11.06 10l3.72-3.72a.75.75 0 0 0-1.06-1.06L10 8.94 6.28 5.22Z" />
                ) : (
                  <path
                    fillRule="evenodd"
                    d="M2 4.75A.75.75 0 0 1 2.75 4h14.5a.75.75 0 0 1 0 1.5H2.75A.75.75 0 0 1 2 4.75ZM2 10a.75.75 0 0 1 .75-.75h14.5a.75.75 0 0 1 0 1.5H2.75A.75.75 0 0 1 2 10Zm0 5.25a.75.75 0 0 1 .75-.75h14.5a.75.75 0 0 1 0 1.5H2.75a.75.75 0 0 1-.75-.75Z"
                    clipRule="evenodd"
                  />
                )}
              </svg>
            </button>
          </div>
        </div>
        {menuOpen && (
          <div
            id="mobile-menu"
            className="animate-fade-in-up border-t border-zinc-200 bg-surface px-4 py-3 md:hidden"
          >
            <nav aria-label="Mobile">
              <NavLinks pathname={pathname} vertical />
            </nav>
            <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-zinc-200 pt-3">
              <div className="flex items-center gap-2 sm:hidden">
                <ButtonLink href="/quizzes/new" size="sm">
                  Create quiz
                </ButtonLink>
                <ThemeToggle />
              </div>
              <span className="text-sm text-zinc-600">{user.display_name}</span>
              <Button
                variant="ghost"
                size="sm"
                onClick={signOut}
                loading={signingOut}
                className="ml-auto"
              >
                Sign out
              </Button>
            </div>
          </div>
        )}
      </header>
      <main
        id="main"
        key={pathname}
        className="animate-fade-in-up mx-auto w-full max-w-6xl flex-1 px-4 py-8"
      >
        {children}
      </main>
    </div>
  );
}

function NavLinks({ pathname, vertical = false }: { pathname: string; vertical?: boolean }) {
  return (
    <ul className={cn("flex gap-1", vertical && "flex-col")}>
      {NAV.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "relative block rounded-md px-3 py-1.5 text-sm font-medium whitespace-nowrap transition-colors",
                active
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900",
              )}
            >
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
