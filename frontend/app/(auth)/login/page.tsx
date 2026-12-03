import type { Metadata } from "next";
import { Suspense } from "react";

import { Spinner } from "@/components/ui/spinner";
import { LoginForm } from "@/features/auth/auth-forms";

export const metadata: Metadata = { title: "Sign in · QuizCraft AI" };

export default function LoginPage() {
  return (
    <>
      <h1 className="mb-6 text-xl font-semibold text-zinc-900">Sign in</h1>
      <Suspense fallback={<Spinner label="Loading…" />}>
        <LoginForm />
      </Suspense>
    </>
  );
}
