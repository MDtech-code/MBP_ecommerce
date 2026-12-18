// features/auth/social-auth/model/providers/useFacebookAuth.ts
// Facebook's quirks live here: the SDK script bootstrap + FB.login popup.
// The shell only knows `launch()` — script tags and FB globals never leak.
import { useEffect } from "react";
import type { SocialProviderHandle } from "../useSocialAuth";
import { SocialProvider } from "@shared/api";

// The FB SDK injects its own globals — teach TypeScript their shapes.
// Structural typing only: exactly the surface we call, nothing more.
declare global {
  interface Window {
    fbAsyncInit?: () => void;
    FB?: {
      init: (options: {
        appId: string;
        cookie: boolean;
        xfbml: boolean;
        version: string;
      }) => void;
      login: (
        callback: (response: FacebookLoginResponse) => void,
        options: { scope: string },
      ) => void;
    };
  }
}

interface FacebookLoginResponse {
  authResponse?: { accessToken: string } | null;
}

interface UseFacebookAuthArgs {
  onToken: (provider: typeof SocialProvider.FACEBOOK, token: string) => void;
}

export function useFacebookAuth({ onToken }: UseFacebookAuthArgs): SocialProviderHandle {
  // SDK bootstrap: idempotent (script tag added only if missing), so
  // StrictMode's double-run stays harmless. Effect body holds zero setState.
  useEffect(() => {
    window.fbAsyncInit = function () {
      window.FB?.init({
        appId: import.meta.env.VITE_FACEBOOK_APP_ID,
        cookie: true,
        xfbml: true,
        version: "v19.0",
      });
    };

    if (!document.getElementById("facebook-jssdk")) {
      const script = document.createElement("script");
      script.id = "facebook-jssdk";
      script.src = "https://connect.facebook.net/en_US/sdk.js";
      document.body.appendChild(script);
    }
  }, []);

  const launch = (): void => {
    // Optional chaining: if the SDK hasn't loaded yet, click = no-op, not crash.
    window.FB?.login(
      (response) => {
        if (response.authResponse) {
          onToken(SocialProvider.FACEBOOK, response.authResponse.accessToken);
        } else {
          console.warn("Facebook login cancelled or failed");
        }
      },
      { scope: "public_profile,email" },
    );
  };

  return { launch };
}