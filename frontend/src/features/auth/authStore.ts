import { create } from "zustand";

import {
  clearTokens,
  fetchMe,
  loadTokens,
  loginRequest,
  saveTokens,
  setUnauthorizedHandler,
  switchDepartmentRequest,
  type CurrentUser,
  type LoginOptions,
} from "../../api/client";

type AuthStatus = "idle" | "loading" | "authenticated" | "anonymous";

interface AuthState {
  user: CurrentUser | null;
  accessToken: string | null;
  refreshToken: string | null;
  status: AuthStatus;
  login: (
    username: string,
    password: string,
    options?: LoginOptions,
  ) => Promise<CurrentUser>;
  switchDepartment: (departmentId: string) => Promise<CurrentUser>;
  loadMe: () => Promise<void>;
  logout: () => void;
  hasPermission: (code: string) => boolean;
}

const stored = typeof window === "undefined" ? null : loadTokens();

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  accessToken: stored?.access_token ?? null,
  refreshToken: stored?.refresh_token ?? null,
  status: stored ? "idle" : "anonymous",

  async login(username, password, options) {
    set({ status: "loading" });
    try {
      const bundle = await loginRequest(username, password, options);
      saveTokens(bundle);
      const user = await fetchMe(bundle.access_token);
      set({
        user,
        accessToken: bundle.access_token,
        refreshToken: bundle.refresh_token,
        status: "authenticated",
      });
      return user;
    } catch (error) {
      clearTokens();
      set({
        user: null,
        accessToken: null,
        refreshToken: null,
        status: "anonymous",
      });
      throw error;
    }
  },

  async switchDepartment(departmentId) {
    const token = get().accessToken;
    if (!token) {
      throw new Error("未登录");
    }
    const bundle = await switchDepartmentRequest(departmentId, token);
    saveTokens(bundle);
    const user = await fetchMe(bundle.access_token);
    set({
      user,
      accessToken: bundle.access_token,
      refreshToken: bundle.refresh_token,
      status: "authenticated",
    });
    return user;
  },

  async loadMe() {
    const token = get().accessToken;
    if (!token) {
      set({ status: "anonymous" });
      return;
    }
    set({ status: "loading" });
    try {
      const user = await fetchMe(token);
      set({ user, status: "authenticated" });
    } catch {
      clearTokens();
      set({
        user: null,
        accessToken: null,
        refreshToken: null,
        status: "anonymous",
      });
    }
  },

  logout() {
    clearTokens();
    set({
      user: null,
      accessToken: null,
      refreshToken: null,
      status: "anonymous",
    });
  },

  hasPermission(code) {
    return get().user?.permissions.includes(code) ?? false;
  },
}));

setUnauthorizedHandler(() => {
  useAuthStore.getState().logout();
});
