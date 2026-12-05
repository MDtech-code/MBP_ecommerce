// useBootstrapAuth.ts — restores the session once on app start:
// refresh probe → profile fetch → store. Known-guest browsers skip instantly.

import { useEffect } from "react";
import { accountService } from "@shared/api";
import { setAuthToken, clearAuth, hasSessionMarker, markSessionExists } from "@shared/lib";
import { useAuthStore } from "@entities/user";
import type { ExtractedResponse } from "@shared/api";
import type { AuthUser } from "@entities/user";

// Trust boundary: services are still plain JS, so their results come back
// untyped. These shapes describe what this hook actually reads from them.
// Both casts disappear when the services convert to .ts.
interface BootstrapPayload {
  access: string;
}

let bootstrapPromise: Promise<void> | null = null;

export function useBootstrapAuth(): void {
  const setBootstrapping = useAuthStore((state) => state.setBootstrapping);
  const setUser = useAuthStore((state) => state.setUser);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);

  useEffect(() => {
    if (isAuthenticated) {
      setBootstrapping(false);
      return;
    }

    if (sessionStorage.getItem("logged_out") === "true") {
      setBootstrapping(false);
      return;
    }
    if (!hasSessionMarker()) {
      setBootstrapping(false);
      return;
    }

    if (bootstrapPromise) {
      bootstrapPromise.finally(() => setBootstrapping(false));
      return;
    }

    const restore = async (): Promise<void> => {
      try {
        
        const refreshResult = (await accountService.bootstrap()) as ExtractedResponse<BootstrapPayload>;
        const newAccessToken = refreshResult?.data?.access;

        if (!newAccessToken) return;

        setAuthToken(newAccessToken);
        markSessionExists();
        try {
          const profileResult = (await accountService.getProfile()) as ExtractedResponse<AuthUser>;
          // Backend always sends the user on success — assert the normal case.
          setUser(profileResult.data as AuthUser);
        } catch {
          clearAuth();
        }
      } catch {
        // Silent failure — user stays unauthenticated
      }
    };

    bootstrapPromise = restore();

    bootstrapPromise.finally(() => {
      setBootstrapping(false);
    });

    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}