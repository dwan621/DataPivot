import { useQuery } from "@tanstack/react-query";

import { useAuthStore } from "../features/auth/authStore";
import { apiFetch } from "./client";

export function useApi<T>(path: string, key: string[] = [path]) {
  const token = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: key,
    queryFn: () => apiFetch<T>(path, {}, token),
    enabled: Boolean(token),
  });
}

export async function apiPost<T>(path: string, body: unknown, token: string | null): Promise<T> {
  return apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) }, token);
}
