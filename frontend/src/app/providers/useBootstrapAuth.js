
import { useEffect } from "react";
import { accountService } from "@shared/api";
import { setAuthToken,clearAuth, hasSessionMarker, markSessionExists } from "@shared/lib";
import { useAuthStore } from "@entities/user";


let bootstrapPromise = null;

export function useBootstrapAuth() {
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

    const restore = async () => {
      try {
        console.log("jani ma kasa run ho gya ")
        const refreshResult = await accountService.bootstrap();
        const newAccessToken = refreshResult?.data?.access;

        if (!newAccessToken) return;

        setAuthToken(newAccessToken);
        markSessionExists();
        try {
          const profileResult = await accountService.getProfile();
          setUser(profileResult.data);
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
