export interface TokenBundle {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface CurrentUser {
  id: string;
  username: string;
  display_name: string;
  roles: string[];
  permissions: string[];
}

const TOKEN_KEY = "datapivot.tokens";

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function loadTokens(): TokenBundle | null {
  try {
    const raw = localStorage.getItem(TOKEN_KEY);
    return raw ? (JSON.parse(raw) as TokenBundle) : null;
  } catch {
    return null;
  }
}

export function saveTokens(tokens: TokenBundle): void {
  localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
}

export function clearTokens(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`/api/v1${path}`, { ...options, headers });
  if (!response.ok) {
    let problem: { title?: string; detail?: string; code?: string } = {};
    try {
      problem = (await response.json()) as typeof problem;
    } catch {
      problem = {};
    }
    if (response.status === 401) {
      clearTokens();
      unauthorizedHandler?.();
    }
    throw new ApiError(
      response.status,
      problem.code ?? problem.title ?? "request_failed",
      problem.detail ?? response.statusText,
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function loginRequest(username: string, password: string): Promise<TokenBundle> {
  return apiFetch<TokenBundle>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export async function fetchMe(accessToken: string): Promise<CurrentUser> {
  return apiFetch<CurrentUser>("/auth/me", {}, accessToken);
}
