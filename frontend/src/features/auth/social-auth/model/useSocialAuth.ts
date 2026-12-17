// features/auth/social-auth/model/useSocialAuth.ts
// The SHARED brain of social auth — provider-agnostic by design.
// Each provider's quirks live in model/providers/*; adding a provider
// (Apple, GitHub…) = one new provider file + one button config entry.
import { useNavigate } from "react-router-dom";
import { useAuthStore } from "@entities/user";
import type { LoginPayload } from "@entities/user";
import { useSocialLogin } from "../../api/useAuthMutations";
import { normalizeError } from "@shared/api";
import type { ExtractedResponse } from "@shared/api";

// Provider slugs — must match the backend SocialAuthSerializer's list
// (which borrows it from auth_strategy_registry).
export type SocialProvider = "google" | "facebook";

// The uniform contract every provider hook fulfills: "open the popup".
export interface SocialProviderHandle {
  launch: () => void;
}

interface UseSocialAuthResult {
  handleSocialAuth: (provider: SocialProvider, token: string, rememberMe?: boolean) => void;
  isPending: boolean;
  formError: string | null;
  formErrorCode: string | null;
  reset: () => void;
}

export function useSocialAuth(): UseSocialAuthResult {
  const navigate = useNavigate();
  const login = useAuthStore((s) => s.login);

  const {
    mutate: socialLogin,
    isPending,
    isError,
    error,
    reset,
  } = useSocialLogin();

  const normalized = isError ? normalizeError(error) : null;
  const formError: string | null = normalized?.errors?.non_fields?.message ?? null;
  const formErrorCode: string | null = normalized?.errors?.non_fields?.code ?? null;

    const handleSocialAuth = (
    provider: SocialProvider,
    token: string,
    rememberMe = false,
  ): void => {
    // Clear the previous attempt's error before a new one flies.
    reset();

    socialLogin(
      { provider, token, remember_me: rememberMe },
      {
        onSuccess: (data) => {
          // Trust boundary: services are still plain JS. One cast at the
          // edge, fully typed below it — disappears when services convert.
          const payload = data as ExtractedResponse<LoginPayload>;

          // ExtractedResponse.data is `T | null` (error envelopes share the
          // shape). onSuccess only fires on success, so at RUNTIME data is
          // always here — but the TYPE can't know that. Narrow honestly.
          const authPayload = payload.data;
          if (!authPayload) return;

          login({ access: authPayload.access, user: authPayload.user });
          navigate("/");
        },
      },
    );
  };

  return { handleSocialAuth, isPending, formError, formErrorCode, reset };
}