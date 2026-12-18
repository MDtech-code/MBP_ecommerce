// authSession.ts — the local "logged out" reset, shared by the slice (this tab
// logged out) and the cross-tab sync (another tab logged out).
// Deliberately does NOT broadcast: echoing a LOGOUT between tabs loops forever.
// Deliberately does NOT touch zustand state: shared/ cannot import entities/.
import { queryClient } from "./queryClient";
import { clearAuth, clearSessionMarker, markLoggedOut } from "./authToken";

export const resetLocalAuth = (): void => {
  markLoggedOut();
  clearSessionMarker();
  queryClient.cancelQueries();
  queryClient.clear();
  clearAuth();
};