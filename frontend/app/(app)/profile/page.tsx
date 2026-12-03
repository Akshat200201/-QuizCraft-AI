"use client";

import { ThemeToggle, useTheme } from "@/components/theme";
import { Card, PageHeader } from "@/components/ui/feedback";
import { useCurrentUser } from "@/features/auth/api";
import { formatDate } from "@/lib/utils";

export default function ProfilePage() {
  const { data: user } = useCurrentUser();
  const { preference, resolved } = useTheme();
  if (!user) return null;
  return (
    <>
      <PageHeader title="Profile" description="Your account details." />
      <Card className="max-w-xl p-6">
        <dl className="divide-y divide-zinc-100 text-sm">
          <div className="grid grid-cols-3 gap-4 py-3">
            <dt className="font-medium text-zinc-500">Display name</dt>
            <dd className="col-span-2 text-zinc-900">{user.display_name}</dd>
          </div>
          <div className="grid grid-cols-3 gap-4 py-3">
            <dt className="font-medium text-zinc-500">Email</dt>
            <dd className="col-span-2 break-all text-zinc-900">{user.email}</dd>
          </div>
          <div className="grid grid-cols-3 gap-4 py-3">
            <dt className="font-medium text-zinc-500">Member since</dt>
            <dd className="col-span-2 text-zinc-900">{formatDate(user.created_at)}</dd>
          </div>
          <div className="grid grid-cols-3 gap-4 py-3">
            <dt className="font-medium text-zinc-500">Language</dt>
            <dd className="col-span-2 text-zinc-900">English</dd>
          </div>
        </dl>
        <p className="mt-4 text-xs text-zinc-500">
          Editing your profile, password reset and email verification are planned for a later
          release.
        </p>
      </Card>
      <Card className="mt-6 max-w-xl p-6">
        <h2 className="font-semibold text-zinc-900">Appearance</h2>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-zinc-600">
            {preference === "system"
              ? `Following your device setting (currently ${resolved}).`
              : `Always ${preference}.`}{" "}
            Saved on this device.
          </p>
          <ThemeToggle />
        </div>
      </Card>
    </>
  );
}
