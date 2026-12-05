// authToken.ts — in-memory access token vault + cross-tab auth broadcast.
// Owns the Authorization header on the shared axios `api` instance.
// Does not own: refresh token (HttpOnly cookie), user state (authStore).

import { api } from "@shared/api/client";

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