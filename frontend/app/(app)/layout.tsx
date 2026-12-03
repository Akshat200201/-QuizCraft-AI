import { Suspense, type ReactNode } from "react";

import { AppShell } from "@/components/app-shell";
import { PageLoader } from "@/components/ui/spinner";

export default function AuthenticatedLayout({ children }: { children: ReactNode }) {
  // The shell reads the URL (usePathname) and the session at request time, so it
  // streams in behind a boundary instead of blocking prerendering.
  return (
    <Suspense fallback={<PageLoader />}>
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}
