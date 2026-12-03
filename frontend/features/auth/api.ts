import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";

export interface User {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

export const ME_QUERY_KEY = ["me"] as const;

export const authApi = {
  me: () => api<User>("/users/me"),
  login: (email: string, password: string) =>
    api<User>("/auth/login", { method: "POST", json: { email, password }, noRefresh: true }),
  register: (email: string, password: string, displayName?: string) =>
    api<User>("/auth/register", {
      method: "POST",
      json: { email, password, display_name: displayName || null },
      noRefresh: true,
    }),
  logout: () => api<void>("/auth/logout", { method: "POST", noRefresh: true }),
};

export function useCurrentUser() {
  return useQuery({ queryKey: ME_QUERY_KEY, queryFn: authApi.me, staleTime: 60_000 });
}
