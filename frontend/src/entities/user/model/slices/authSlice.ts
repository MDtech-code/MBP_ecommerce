// authSlice.ts — auth state + actions for the UserStore (data & verbs).
// Owns the user/auth flags; does not own the token (authToken.ts) or the
// React Query cache. Types below mirror apps/accounts/serializers.py 1:1.

import { setAuthToken, clearAuth, broadcastLogin, broadcastLogout, queryClient , markSessionExists, clearSessionMarker} from "@shared/lib";
import type { StateCreator } from "zustand";
import type { AuthSlice, AuthStoreMiddleware } from "../types";

export * from "../types";


export const createAuthSlice: StateCreator<AuthSlice, AuthStoreMiddleware, []> =
  (set) => ({
    user: null,
    isAuthenticated: false,
    isBootstrapping: true,

    login: (data) => {
      sessionStorage.removeItem("logged_out");
      markSessionExists(); 
      setAuthToken(data.access);
      broadcastLogin();
      set(
        { user: data.user, isAuthenticated: true },
        false,
        "auth/login", // devtools action label
      );
    },

    setUser: (user) => {
      set({ user, isAuthenticated: true });
    },

    setBootstrapping: (value) => {
      set({ isBootstrapping: value });
    },

    logout: () => {
      sessionStorage.setItem("logged_out", "true");
      clearSessionMarker(); 
      queryClient.cancelQueries();
      queryClient.clear();
      clearAuth();
      broadcastLogout();
      set(
        { user: null, isAuthenticated: false },
        false,
        "auth/logout",
      );
    },
  });