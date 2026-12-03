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
  departments: Array<{ id: string; name: string; code: string }>;
  active_department_id: string | null;
}

export interface DepartmentOption {
  id: string;
  name: string;
  code: string;
}

export interface CaptchaResponse {
  captcha_id: string;
  image: string;
  debug_code?: string | null;
}

export interface LoginOptions {
  captchaId?: string | null;
  captchaCode?: string | null;
  departmentId?: string | null;
}

export interface RegisterPayload {
  username: string;
  password: string;
  display_name: string;
  email?: string | null;
  department_id?: string | null;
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
    readonly details?: unknown,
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
    let problem: {
      title?: string;
      detail?: string;
      code?: string;
      details?: unknown;
    } = {};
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
      problem.details,
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function loginRequest(
  username: string,
  password: string,
  options: LoginOptions = {},
): Promise<TokenBundle> {
  return apiFetch<TokenBundle>("/auth/login", {
    method: "POST",
    body: JSON.stringify({
      username,
      password,
      captcha_id: options.captchaId || null,
      captcha_code: options.captchaCode || null,
      department_id: options.departmentId || null,
    }),
  });
}

export async function fetchCaptcha(): Promise<CaptchaResponse> {
  return apiFetch<CaptchaResponse>("/auth/captcha");
}

export async function registerRequest(payload: RegisterPayload): Promise<TokenBundle> {
  return apiFetch<TokenBundle>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function switchDepartmentRequest(
  departmentId: string,
  accessToken: string,
): Promise<TokenBundle> {
  return apiFetch<TokenBundle>(
    "/auth/switch-department",
    {
      method: "POST",
      body: JSON.stringify({ department_id: departmentId }),
    },
    accessToken,
  );
}

export async function fetchMe(accessToken: string): Promise<CurrentUser> {
  return apiFetch<CurrentUser>("/auth/me", {}, accessToken);
}
