// authSlice.ts — auth state + actions for the UserStore (data & verbs).
// Owns the user/auth flags; does not own the token (authToken.ts) or the
// React Query cache. Types below mirror apps/accounts/serializers.py 1:1.

import { setAuthToken, clearAuth, broadcastLogin, broadcastLogout, queryClient , markSessionExists, clearSessionMarker,markLoggedOut,clearLoggedOut} from "@shared/lib";
import type { StateCreator } from "zustand";
import type { AuthSlice, AuthStoreMiddleware } from "../types";

export * from "../types";


export const createAuthSlice: StateCreator<AuthSlice, AuthStoreMiddleware, []> =
  (set) => ({
    user: null,
    isAuthenticated: false,
    isBootstrapping: true,

    login: (data) => {
      clearLoggedOut();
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
      markLoggedOut();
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