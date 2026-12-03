import type { Metadata } from "next";

import { RegisterForm } from "@/features/auth/auth-forms";

export const metadata: Metadata = { title: "Create account · QuizCraft AI" };

export default function RegisterPage() {
  return (
    <>
      <h1 className="mb-6 text-xl font-semibold text-zinc-900">Create your account</h1>
      <RegisterForm />
    </>
  );
}
