// features/auth/verify-email/model/useResendEmail.ts
// The MANUAL RESEND flow: cookie email snapshot → POST resend → cooldown.
// Cooldown clocks live at the EVENT SOURCE (mutate callbacks), not in effects.
import { useState } from "react";
import { useResendVerification } from "../../api/useAuthMutations";
import { normalizeError } from "@shared/api";
import { getCookie, COOKIE_NAMES, useCountdown } from "@shared/lib";
import { AxiosError } from "axios";

// Client-side politeness window after each successful send. A 429 from
// the server overrides it with meta.rateLimit.resetAt — the real wall.
const RESEND_COOLDOWN_MS = 60 * 1000;

export function useResendEmail() {
  // Mount-time snapshot: the cookie mirrors the token's 24h life, but the
  // page needs a stable value for resend across re-renders.
  const [email] = useState<string>(
    () => getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) ?? "",
  );

  // Button-driven mutation → observer state is reliable here (no StrictMode
  // eviction risk: by the time a human clicks, the mount dance is over).
  const {
    mutate: resendVerification,
    isPending: isResending,
    isError: isResendError,
    isSuccess: isResendSuccess,
    error: resendError,
  } = useResendVerification();

  const [resendUnlockAt, setResendUnlockAt] = useState<string | null>(null);
  const { isActive: isCooldownActive, formatted: cooldownLabel } =
    useCountdown(resendUnlockAt);

  const handleResend = () => {
    if (!email || isResending || isCooldownActive) return;

    resendVerification(
      { email },
      {
        onSuccess: () => {
          setResendUnlockAt(
            new Date(Date.now() + RESEND_COOLDOWN_MS).toISOString(),
          );
        },
        onError: (err: Error) => {
          // React Query types mutation errors as plain Error — but axios 429s
          // carry the response. Narrow with instanceof instead of trusting the shape.
          if (err instanceof AxiosError && err.response?.status === 429) {
            const data = err.response.data as
              | { meta?: { rateLimit?: { resetAt?: string } } }
              | undefined;
            const resetAt = data?.meta?.rateLimit?.resetAt;
            if (typeof resetAt === "string") setResendUnlockAt(resetAt); // server truth
          }
        },
      },
    );
  };

  const resendNormalized = isResendError ? normalizeError(resendError) : null;
  const resendErrorMsg =
    resendNormalized?.errors?.non_fields?.message ??
    resendNormalized?.message ??
    null;

  const resendSuccessMsg = isResendSuccess
    ? "Verification email sent. Please check your inbox."
    : null;

  return {
    email,
    isResending,
    isCooldownActive,
    cooldownLabel,
    resendErrorMsg,
    resendSuccessMsg,
    handleResend,
  };
}