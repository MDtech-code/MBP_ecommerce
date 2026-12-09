// features/auth/model/useEmailResend.ts
// The shared resend mission (used by verify-email AND login pages): one
// mutation observer, one politeness clock, one 429-truth handler. Consumers
// keep their own email-source logic and message mapping. Lives in model/
// — the auth-wide shared ground — because it serves two workflow folders.
import { useState, useCallback } from "react";
import { useResendVerification } from "../api/useAuthMutations";
import { useCountdown } from "@shared/lib";
import { AxiosError } from "axios";

const RESEND_COOLDOWN_MS = 60 * 1000;

interface UseEmailResendResult {
  triggerResend: (email: string) => void;
  isResending: boolean;
  isResendSuccess: boolean;
  isResendError: boolean;
  error: Error | null;
  isResendCooldown: boolean;
  resendCooldownLabel: string;
}

export function useEmailResend(): UseEmailResendResult {
  const {
    mutate: resendVerification,
    isPending: isResending,
    isSuccess: isResendSuccess,
    isError: isResendError,
    error,
  } = useResendVerification();

  const [resendUnlockAt, setResendUnlockAt] = useState<string | null>(null);
  const { isActive: isResendCooldown, formatted: resendCooldownLabel } =
    useCountdown(resendUnlockAt);

  const triggerResend = useCallback(
    (email: string) => {
      if (!email || isResending || isResendCooldown) return;

      resendVerification(
        { email },
        {
          onSuccess: () => {
            // Politeness: one send per minute; the server's 3/hour wall
            // stays the real wall behind this.
            setResendUnlockAt(
              new Date(Date.now() + RESEND_COOLDOWN_MS).toISOString(),
            );
          },
          onError: (err: Error) => {
            // 429 → count down to the SERVER's unlock (meta.rateLimit.resetAt).
            if (err instanceof AxiosError && err.response?.status === 429) {
              const data = err.response.data as
                | { meta?: { rateLimit?: { resetAt?: string } } }
                | undefined;
              const resetAt = data?.meta?.rateLimit?.resetAt;
              if (typeof resetAt === "string") setResendUnlockAt(resetAt);
            }
          },
        },
      );
    },
    [isResending, isResendCooldown, resendVerification],
  );

  return {
    triggerResend,
    isResending,
    isResendSuccess,
    isResendError,
    error,
    isResendCooldown,
    resendCooldownLabel,
  };
}