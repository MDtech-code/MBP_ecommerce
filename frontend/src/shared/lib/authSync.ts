// authSync.ts — syncs auth across browser tabs via the `storage` event:
// logout in one tab logs out everywhere; login propagates the same way.

import { clearAuth, AUTH_EVENT_KEY,  markLoggedOut, clearLoggedOut,type AuthEvent } from "./authToken";
import { resetLocalAuth } from "./authSession";

// Type guard: JSON.parse gives `unknown`; this check narrows it to AuthEvent.
const isAuthEvent = (value: unknown): value is AuthEvent => {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return candidate.type === "LOGIN" || candidate.type === "LOGOUT";
};

// Returns a cleanup function — usable directly as a React effect.
export const initAuthSync = (): (() => void) => {
  const handler = (event: StorageEvent): void => {
    // newValue is null when a storage item is removed (or cleared).
    if (event.key !== AUTH_EVENT_KEY || event.newValue === null) return;

    try {
      const parsed: unknown = JSON.parse(event.newValue);
      if (!isAuthEvent(parsed)) return;

      if (parsed.type === "LOGOUT") {
        resetLocalAuth();
        window.location.href = "/login";
      }

      if (parsed.type === "LOGIN") {
        clearLoggedOut();
        window.location.href = "/";
      }
    } catch {
      // invalid JSON in storage — ignore
    }
  };

  window.addEventListener("storage", handler);
  return () => window.removeEventListener("storage", handler);
};