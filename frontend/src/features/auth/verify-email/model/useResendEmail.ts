// features/auth/verify-email/model/useResendEmail.ts
// Verify-email page's resend flow: email from the cookie passenger,
// all mutation/cooldown machinery delegated to the shared core hook.
import { useCallback, useState } from "react";
import { normalizeError,extractErrors } from "@shared/api";
import { getCookie, COOKIE_NAMES } from "@shared/lib";
import { useEmailResend } from "../../model/useEmailResend";

export function useResendEmail() {
  // Mount-time snapshot: the cookie mirrors the token's 24h life, but the
  // page needs a stable value for resend across re-renders.
  const [email] = useState<string>(
    () => getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) ?? "",
  );

  const {
    triggerResend,
    isResending,
    isResendSuccess,
    isResendError,
    error,
    isResendCooldown,
    resendCooldownLabel,
  } = useEmailResend();

  const handleResend = useCallback(() => {
    triggerResend(email);
  }, [email, triggerResend]);

  const normalized = isResendError ? normalizeError(error) : null;
  const { formError: resendFormError } = extractErrors(normalized);
  const resendErrorMsg = resendFormError ?? normalized?.message ?? null;
  const resendSuccessMsg = isResendSuccess
    ? "Verification email sent. Please check your inbox."
    : null;

  // Same keys as before — the verify-email page is untouched by the refactor.
  return {
    email,
    isResending,
    isCooldownActive: isResendCooldown,
    cooldownLabel: resendCooldownLabel,
    resendErrorMsg,
    resendSuccessMsg,
    handleResend,
  };
}
// // features/auth/verify-email/model/useResendEmail.ts
// // The MANUAL RESEND flow: cookie email snapshot → POST resend → cooldown.
// // Cooldown clocks live at the EVENT SOURCE (mutate callbacks), not in effects.
// import { useState } from "react";
// import { useResendVerification } from "../../api/useAuthMutations";
// import { normalizeError } from "@shared/api";
// import { getCookie, COOKIE_NAMES, useCountdown } from "@shared/lib";
// import { AxiosError } from "axios";

// // Client-side politeness window after each successful send. A 429 from
// // the server overrides it with meta.rateLimit.resetAt — the real wall.
// const RESEND_COOLDOWN_MS = 60 * 1000;

// export function useResendEmail() {
//   // Mount-time snapshot: the cookie mirrors the token's 24h life, but the
//   // page needs a stable value for resend across re-renders.
//   const [email] = useState<string>(
//     () => getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) ?? "",
//   );

//   // Button-driven mutation → observer state is reliable here (no StrictMode
//   // eviction risk: by the time a human clicks, the mount dance is over).
//   const {
//     mutate: resendVerification,
//     isPending: isResending,
//     isError: isResendError,
//     isSuccess: isResendSuccess,
//     error: resendError,
//   } = useResendVerification();

//   const [resendUnlockAt, setResendUnlockAt] = useState<string | null>(null);
//   const { isActive: isCooldownActive, formatted: cooldownLabel } =
//     useCountdown(resendUnlockAt);

//   const handleResend = () => {
//     if (!email || isResending || isCooldownActive) return;

//     resendVerification(
//       { email },
//       {
//         onSuccess: () => {
//           setResendUnlockAt(
//             new Date(Date.now() + RESEND_COOLDOWN_MS).toISOString(),
//           );
//         },
//         onError: (err: Error) => {
//           // React Query types mutation errors as plain Error — but axios 429s
//           // carry the response. Narrow with instanceof instead of trusting the shape.
//           if (err instanceof AxiosError && err.response?.status === 429) {
//             const data = err.response.data as
//               | { meta?: { rateLimit?: { resetAt?: string } } }
//               | undefined;
//             const resetAt = data?.meta?.rateLimit?.resetAt;
//             if (typeof resetAt === "string") setResendUnlockAt(resetAt); // server truth
//           }
//         },
//       },
//     );
//   };

//   const resendNormalized = isResendError ? normalizeError(resendError) : null;
//   const resendErrorMsg =
//     resendNormalized?.errors?.non_fields?.message ??
//     resendNormalized?.message ??
//     null;

//   const resendSuccessMsg = isResendSuccess
//     ? "Verification email sent. Please check your inbox."
//     : null;

//   return {
//     email,
//     isResending,
//     isCooldownActive,
//     cooldownLabel,
//     resendErrorMsg,
//     resendSuccessMsg,
//     handleResend,
//   };
// }