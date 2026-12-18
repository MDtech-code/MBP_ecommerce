// authToken.ts — in-memory access token vault + cross-tab auth broadcast.
// Owns the Authorization header on the shared axios `api` instance.
// Does not own: refresh token (HttpOnly cookie), user state (authStore).

import { api } from "@shared/api/client";


export const HAD_SESSION_KEY = "mbp_had_session" as const;

export const markSessionExists = (): void => {
  localStorage.setItem(HAD_SESSION_KEY, "1");
};

export const clearSessionMarker = (): void => {
  localStorage.removeItem(HAD_SESSION_KEY);
};

export const hasSessionMarker = (): boolean =>
  localStorage.getItem(HAD_SESSION_KEY) !== null;

export const AUTH_EVENT_KEY = "auth_event" as const;

type AuthEventType = "LOGIN" | "LOGOUT";

export interface AuthEvent {
  type: AuthEventType;
  time: number;
}

let accessToken: string | null = null;

export const setAuthToken = (token: string): void => {
  accessToken = token;
  if (token) {
    api.defaults.headers.common["Authorization"] = `Bearer ${token}`;
  } else {
    delete api.defaults.headers.common["Authorization"];
  }
};

export const getAuthToken = (): string | null => accessToken;
export const hasAuthToken = (): boolean => !!accessToken;

export const clearAuth = (): void => {
  accessToken = null;
  delete api.defaults.headers.common["Authorization"];
};

const broadcastAuthEvent = (event: AuthEvent): void => {
  localStorage.setItem(AUTH_EVENT_KEY, JSON.stringify(event));
};

export const broadcastLogin = (): void =>
  broadcastAuthEvent({ type: "LOGIN", time: Date.now() });

export const broadcastLogout = (): void =>
  broadcastAuthEvent({ type: "LOGOUT", time: Date.now() });



// Per-tab "this tab logged out" flag. sessionStorage, not localStorage:
// it lasts only for this tab. The key stays private so nothing writes the
// raw string directly; use these helpers only.
const LOGGED_OUT_KEY = "logged_out" as const;

export const markLoggedOut = (): void => {
  sessionStorage.setItem(LOGGED_OUT_KEY, "true");
};

export const clearLoggedOut = (): void => {
  sessionStorage.removeItem(LOGGED_OUT_KEY);
};

export const isLoggedOut = (): boolean =>
  sessionStorage.getItem(LOGGED_OUT_KEY) === "true";