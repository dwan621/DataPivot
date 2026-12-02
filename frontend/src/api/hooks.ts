import { useQuery, useQueryClient } from "@tanstack/react-query";

import { useAuthStore } from "../features/auth/authStore";
import { apiFetch } from "./client";

interface UseApiOptions {
  refetchInterval?:
    number | false | ((query: { state: { data: unknown } }) => number | false | undefined);
}

export function useApi<T>(path: string, key: string[] = [path], options: UseApiOptions = {}) {
  const token = useAuthStore((state) => state.accessToken);
  return useQuery({
    queryKey: key,
    queryFn: () => apiFetch<T>(path, {}, token),
    enabled: Boolean(token),
    refetchInterval: options.refetchInterval as never,
  });
}

/** 任一写操作成功后调用，让所有活跃查询重新拉取，避免跨页数据过期。 */
export function useRefreshAll() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries();
}

export async function apiPost<T>(path: string, body: unknown, token: string | null): Promise<T> {
  return apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) }, token);
}

export async function apiPut<T>(path: string, body: unknown, token: string | null): Promise<T> {
  return apiFetch<T>(path, { method: "PUT", body: JSON.stringify(body) }, token);
}

export async function apiDelete(path: string, token: string | null): Promise<void> {
  await apiFetch<void>(path, { method: "DELETE" }, token);
}

export async function apiUpload<T>(
  path: string,
  formData: FormData,
  token: string | null,
): Promise<T> {
  const headers = new Headers();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(`/api/v1${path}`, {
    method: "POST",
    body: formData,
    headers,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const problem = (await response.json()) as { detail?: string; title?: string };
      detail = problem.detail ?? problem.title ?? detail;
    } catch {
      // keep status text
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}
