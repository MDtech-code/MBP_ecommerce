// features/auth/verify-email/model/useEmailVerification.ts
// The AUTO-VERIFY flow: token in URL → one POST → hold the success beat → login.
// Sibling useResendEmail owns the resend flow — no shared state between them.
import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useVerifyEmail } from "../../api/useAuthMutations";
import { normalizeError } from "@shared/api";
import { clearCookie, COOKIE_NAMES } from "@shared/lib";

// How long the "Email verified! Redirecting..." beat stays visible before
// the hop to /login. Purely a pacing decision — tune freely.
const SUCCESS_HOLD_MS = 3200;

// String states are typo magnets — the union makes "verfiying" a COMPILE error.
type VerifyEmailPhase = "idle" | "success" | "error";

export function useEmailVerification() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const tokenFromUrl = searchParams.get("token");

  // The mutation PROMISE drives the outcome, not observer state:
  // StrictMode's cleanup evicts the observer from the in-flight mutation
  // (query-core onUnsubscribe → removeObserver) — a promise always delivers.
  const { mutateAsync: verifyEmailAsync } = useVerifyEmail();

  const firedFor = useRef<string | null>(null);
  // True while the component is off-screen — a hold that outlives the page
  // must never navigate on behalf of a user who already left (kidnap guard).
  const disposed = useRef(false);
  const [phase, setPhase] = useState<VerifyEmailPhase>("idle");
  const [verifyErr, setVerifyErr] = useState<unknown>(null);

  // The effect body holds ZERO synchronous setState — "verifying" is derived
  // in render below; outcome setStates live in ASYNC promise callbacks.
  useEffect(() => {
    disposed.current = false; // StrictMode remount re-arms the guard

    if (tokenFromUrl && firedFor.current !== tokenFromUrl) {
      firedFor.current = tokenFromUrl;

      verifyEmailAsync({ token: tokenFromUrl })
        .then(() => {
          setPhase("success");
          // Beat 2: let the success text live for a moment — a jump-cut
          // straight to /login reads as "what just happened?" to the user.
          return new Promise((resolve) => setTimeout(resolve, SUCCESS_HOLD_MS));
        })
        .then(() => {
          if (disposed.current) return; // user left mid-hold — no kidnap
          clearCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL);
          navigate("/login", {
            replace: true,
            state: { message: "Email verified. You can now log in." },
          });
        })
        .catch((err: unknown) => {
          setPhase("error");
          setVerifyErr(err);
        });
    }

    return () => {
      disposed.current = true;
    };
  }, [tokenFromUrl, verifyEmailAsync, navigate]);

  // Derived UI state — token present + no outcome yet = mid-verification.
  const isVerifying = !!tokenFromUrl && phase === "idle";

  const verifyNormalized = verifyErr ? normalizeError(verifyErr) : null;
  const verifyErrorMsg =
    verifyNormalized?.errors?.non_fields?.message ??
    verifyNormalized?.message ??
    null;

  return {
    tokenFromUrl,
    isVerifying,
    isVerifySuccess: phase === "success",
    verifyErrorMsg,
  };
}