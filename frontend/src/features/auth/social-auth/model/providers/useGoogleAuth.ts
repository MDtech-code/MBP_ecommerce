// features/auth/social-auth/model/providers/useGoogleAuth.ts
// Google's quirks live here: @react-oauth/google popup flow + scopes.
// The shell only knows `launch()` — Google details never leak outward.
import { useGoogleLogin } from "@react-oauth/google";
import { SocialProvider } from "@shared/api";
import type { SocialProviderHandle } from "../useSocialAuth";

interface UseGoogleAuthArgs {
  onToken: (provider: typeof SocialProvider.GOOGLE, token: string) => void;
}

export function useGoogleAuth({ onToken }: UseGoogleAuthArgs): SocialProviderHandle {
  const launch = useGoogleLogin({
    onSuccess: (tokenResponse) => onToken(SocialProvider.GOOGLE, tokenResponse.access_token),
    onError: () => console.warn("Google login cancelled or failed"),
    scope: "openid email profile",
  });

  return { launch };
}