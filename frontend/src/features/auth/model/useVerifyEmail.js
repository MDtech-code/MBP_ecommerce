// src/features/auth/model/useVerifyEmail.js
import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useVerifyEmail, useResendVerification } from "../api/useAuthMutations";
import { normalizeError } from "@shared/api";
import { getCookie, clearCookie, COOKIE_NAMES, useCountdown } from "@shared/lib";

const RESEND_COOLDOWN_MS = 60 * 1000;

// How long the "Email verified! Redirecting..." beat stays visible
// before we hop to /login. Purely a pacing decision — tune freely.
const SUCCESS_HOLD_MS = 1200;

export function useVerifyEmailPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const tokenFromUrl = searchParams.get("token");

  const [email] = useState(
    () => getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) ?? "",
  );

  const { mutateAsync: verifyEmailAsync } = useVerifyEmail();

  const {
    mutate: resendVerification,
    isPending: isResending,
    isError: isResendError,
    isSuccess: isResendSuccess,
    error: resendError,
  } = useResendVerification();

  const firedFor = useRef(null);
  // True while the component is away from the screen — a hold that outlives
  // the page must never navigate on behalf of a user who already left.
  const disposed = useRef(false);
  const [phase, setPhase] = useState("idle"); // 'idle' = no outcome yet | 'success' | 'error'
  const [verifyErr, setVerifyErr] = useState(null);

  const [resendUnlockAt, setResendUnlockAt] = useState(null);
  const { isActive: isCooldownActive, formatted: cooldownLabel } =
    useCountdown(resendUnlockAt);

  // ── Auto-verify: fire once per token, outcome via the promise ───────────
  // StrictMode-safe (a promise can't be evicted like the observer) AND
  // clean: the effect body contains ZERO setState — "verifying" is derived
  // in render below, so React never pays a cascading re-render here.
  useEffect(() => {

    disposed.current = false;
    if (!tokenFromUrl || firedFor.current === tokenFromUrl) return;
    firedFor.current = tokenFromUrl;

    verifyEmailAsync({ token: tokenFromUrl })
      .then(() => {
          setPhase("success");
          // Beat 2: let the success text live for a moment — the story
          // needs its middle, otherwise it's a jump-cut to /login.
          return new Promise((resolve) => setTimeout(resolve, SUCCESS_HOLD_MS));
        })
      .then(() => {
        if (disposed.current) return; 
        clearCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL);
        navigate("/login", {
          replace: true,
          state: { message: "Email verified. You can now log in." },
        });
      })
      .catch((err) => {
        setPhase("error");
        setVerifyErr(err);
      });

      return () => {
      disposed.current = true;
    };
  }, [tokenFromUrl, verifyEmailAsync, navigate]);

  // ── Derived UI state — no "verifying" state variable exists ──────────────
  // Token present + no outcome yet = we are mid-verification. Computed at
  // render time (the React-docs answer to "state based on other state").
  const isVerifying = !!tokenFromUrl && phase === "idle";
  const isVerifySuccess = phase === "success";

  // ── Manual resend — cooldown clocks live at the EVENT SOURCE ────────────
  // Per-call mutate callbacks instead of effects watching observer flags:
  // no state-in-effect chain, and the 429 truth lands in the same place.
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
        onError: (err) => {
          const resetAt = err?.response?.data?.meta?.rateLimit?.resetAt;
          if (err?.response?.status === 429 && typeof resetAt === "string") {
            setResendUnlockAt(resetAt); // server truth beats our guess
          }
        },
      },
    );
  };

  // ── Message mapping (reads only — same normalize pipeline) ──────────────
  const verifyNormalized = verifyErr ? normalizeError(verifyErr) : null;
  const verifyErrorMsg =
    verifyNormalized?.errors?.non_fields?.message ??
    verifyNormalized?.message ??
    null;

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
    tokenFromUrl,
    isVerifying,
    isResending,
    isCooldownActive,
    cooldownLabel,
    isVerifySuccess,
    verifyErrorMsg,
    resendErrorMsg,
    resendSuccessMsg,
    handleResend,
  };
}
// // src/features/auth/model/useVerifyEmail.js
// import { useEffect, useRef, useState } from "react";
// import { useNavigate, useSearchParams } from "react-router-dom";
// import { useVerifyEmail, useResendVerification } from "../api/useAuthMutations";
// import { normalizeError } from "@shared/api";
// import { getCookie, clearCookie, COOKIE_NAMES } from "@shared/lib";

// export function useVerifyEmailPage() {
//   const navigate = useNavigate();
//   const [searchParams] = useSearchParams();
//   const tokenFromUrl = searchParams.get("token");

//   // Mount-time snapshot: cookie expires after 15 min, but the page needs a
//   // stable value for display + resend after long waits.
//   const [email] = useState(
//     () => getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) ?? "",
//   );

//   // Auto-verify uses the MUTATION PROMISE (mutateAsync), not observer state:
//   // StrictMode's cleanup evicts the observer from the in-flight mutation
//   // (query-core onUnsubscribe → removeObserver), so isSuccess never arrives.
//   // A promise can't be unsubscribed from its own work — it always delivers.
//   const { mutateAsync: verifyEmailAsync } = useVerifyEmail();

//   // Resend is button-driven → observer state is reliable here.
//   const {
//     mutate: resendVerification,
//     isPending: isResending,
//     isError: isResendError,
//     isSuccess: isResendSuccess,
//     error: resendError,
//   } = useResendVerification();

//   const firedFor = useRef(null);
//   const [phase, setPhase] = useState("idle"); // 'idle' | 'verifying' | 'success' | 'error'
//   const [verifyErr, setVerifyErr] = useState(null);

//   // ── Auto-verify: fire once per token, outcome via the promise ───────────
//   useEffect(() => {
//     if (!tokenFromUrl || firedFor.current === tokenFromUrl) return;
//     firedFor.current = tokenFromUrl;
//     setPhase("verifying");

//     verifyEmailAsync({ token: tokenFromUrl })
//       .then(() => {
//         setPhase("success");
//         clearCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL);
//         navigate("/login", {
//           replace: true,
//           state: { message: "Email verified. You can now log in." },
//         });
//       })
//       .catch((err) => {
//         setPhase("error");
//         setVerifyErr(err);
//       });
//   }, [tokenFromUrl, verifyEmailAsync, navigate]);

//   // ── Manual resend ────────────────────────────────────────────────────────
//   const handleResend = () => {
//     if (!email || isResending) return;
//     resendVerification({ email });
//   };

//   // ── Message mapping (same normalize pipeline as before) ─────────────────
//   const verifyNormalized = verifyErr ? normalizeError(verifyErr) : null;
//   const verifyErrorMsg =
//     verifyNormalized?.errors?.non_fields?.message ??
//     verifyNormalized?.message ??
//     null;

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
//     tokenFromUrl,
//     isVerifying: phase === "verifying",
//     isResending,
//     isVerifySuccess: phase === "success",
//     verifyErrorMsg,
//     resendErrorMsg,
//     resendSuccessMsg,
//     handleResend,
//   };
// }

// // src/features/auth/model/useVerifyEmail.js
// import { useEffect, useRef, useState } from "react";
// import { useNavigate, useSearchParams } from "react-router-dom";
// import { useVerifyEmail, useResendVerification } from "../api/useAuthMutations";
// import { normalizeError } from "@shared/api";
// import { getCookie, clearCookie, COOKIE_NAMES } from "@shared/lib";

// export function useVerifyEmailPage() {
//   const navigate = useNavigate();
//   const [searchParams] = useSearchParams();
//   const tokenFromUrl = searchParams.get("token");

  
//   const [email] = useState(
//     () => getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) ?? "",
//   );

//   const {
//     mutate: verifyEmail,
//     isPending: isVerifyingMutation,
//     isSuccess: isVerifySuccess,
//     error: verifyError,
//   } = useVerifyEmail();

//   const {
//     mutate: resendVerification,
//     isPending: isResending,
//     isError: isResendError,
//     isSuccess: isResendSuccess,
//     error: resendError,
//   } = useResendVerification();

//   // ── Auto-verify: fire once per token ─────────────────────────────────────
//   // The ref survives StrictMode's setup → cleanup → setup cycle (same
//   // instance), so the single-use token is POSTed exactly once.
//   const firedFor = useRef(null);

//   useEffect(() => {
//     if (!tokenFromUrl || firedFor.current === tokenFromUrl) return;
//     firedFor.current = tokenFromUrl;
//     verifyEmail({ token: tokenFromUrl });
//   }, [tokenFromUrl, verifyEmail]);

//   // ── Success: ONE place navigates, ONE place clears the cookie ───────────
//   useEffect(() => {
//     if (!isVerifySuccess) return;
//     // The email passenger's job is done — clear the real cookie we read.
//     clearCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL);
//     navigate("/login", {
//       replace: true, // Back never returns to a used-token URL
//       state: { message: "Email verified. You can now log in." },
//     });
//   }, [isVerifySuccess, navigate]);

//   // ── Manual resend ────────────────────────────────────────────────────────
//   const handleResend = () => {
//     if (!email || isResending) return;
//     resendVerification({ email });
//   };

//   // ── Message mapping (same normalize pipeline as before) ─────────────────
//   const verifyNormalized = verifyError ? normalizeError(verifyError) : null;
//   const verifyErrorMsg =
//     verifyNormalized?.errors?.non_fields?.message ??
//     verifyNormalized?.message ??
//     null;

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
//     tokenFromUrl,
//     isVerifying: isVerifyingMutation,
//     isResending,
//     isVerifySuccess,
//     verifyErrorMsg,
//     resendErrorMsg,
//     resendSuccessMsg,
//     handleResend,
//   };
// }













// // src/hooks/account/useVerifyEmailPage.js
// import { useState, useEffect } from "react";
// import { useNavigate, useSearchParams } from "react-router-dom";
// import { useVerifyEmail, useResendVerification } from "../api/useAuthMutations";
// import { normalizeError } from "@shared/api"
// import {getCookie} from  "@shared/lib"

// // MODULE-LEVEL CACHE: Survives React 18 Strict Mode double-mounting!
// let activeToken = null;
// let activePromise = null;
// let cachedStatus = "idle"; // 'idle' | 'verifying' | 'success' | 'error'
// let cachedError = null;

// export function useVerifyEmailPage() {
//   const navigate = useNavigate();
//   const [searchParams] = useSearchParams();

//   const [email] = useState(() => getCookie("pending_verification_email") ?? "");
//   const tokenFromUrl = searchParams.get("token");

//   const [autoStatus, setAutoStatus] = useState(() =>
//     activeToken === tokenFromUrl ? cachedStatus : "idle",
//   );
//   const [autoError, setAutoError] = useState(() =>
//     activeToken === tokenFromUrl ? cachedError : null,
//   );

//   const {
//     mutateAsync: verifyEmailAsync,
//     mutate: verifyEmail,
//     isPending: isVerifyingMutation,
//     isError: isVerifyError,
//     isSuccess: isVerifySuccess,
//     error: verifyError,
//   } = useVerifyEmail();

//   const {
//     mutate: resendVerification,
//     isPending: isResending,
//     isError: isResendError,
//     isSuccess: isResendSuccess,
//     error: resendError,
//   } = useResendVerification();

  

//   // AUTO-VERIFY EFFECT
//   useEffect(() => {
//     console.log(tokenFromUrl)
//     if (!tokenFromUrl) return;

//     // 1. If this exact token hasn't started verifying yet, start now!
//     if (activeToken !== tokenFromUrl) {
//       activeToken = tokenFromUrl;
//       cachedStatus = "verifying";
//       cachedError = null;

//       setTimeout(() => {
//         setAutoStatus("verifying");
//       }, 0);

//       if (verifyEmailAsync) {
//         activePromise = verifyEmailAsync({ token: tokenFromUrl });
//       } else {
//         activePromise = new Promise((resolve, reject) => {
//           verifyEmail(
//             { token: tokenFromUrl },
//             { onSuccess: resolve, onError: reject },
//           );
//         });
//       }
//     }

//     // 2. Attach BOTH Mount 1 and Mount 2 to the exact same verification promise!
//     if (activePromise) {
//       activePromise
//         .then(() => {
//           cachedStatus = "success";
//           setAutoStatus("success");

//           // BULLETPROOF STORAGE CLEARING: Wipes from both session and local storage
//           localStorage.removeItem("pending_verification_email");

//           navigate("/login", {
//             state: { message: "Email verified. You can now log in." },
//           });
//         })
//         .catch((err) => {
//           cachedStatus = "error";
//           cachedError = err;
//           setAutoStatus("error");
//           setAutoError(err);
//         });
//     }
//   }, [tokenFromUrl, verifyEmailAsync, verifyEmail, navigate]);

//   // Manual resend handler
//   const handleResend = () => {
    
//     if (!email || isResending) return;
//     resendVerification({ email});
//   };

//   const effectiveVerifyError = isVerifyError ? verifyError : autoError;
//   const verifyNormalized = effectiveVerifyError
//     ? normalizeError(effectiveVerifyError)
//     : null;
//   const resendNormalized = isResendError ? normalizeError(resendError) : null;

//   const verifyErrorMsg =
//     verifyNormalized?.errors?.non_fields?.message ??
//     verifyNormalized?.message ??
//     null;

//   const resendErrorMsg =
//     resendNormalized?.errors?.non_fields?.message ??
//     resendNormalized?.message ??
//     null;

//   const resendSuccessMsg = isResendSuccess
//     ? "Verification email sent. Please check your inbox."
//     : null;

//   const isVerifying = autoStatus === "verifying" || isVerifyingMutation;
//   const isSuccess = autoStatus === "success" || isVerifySuccess;

//   return {
//     email,
//     tokenFromUrl,
//     isVerifying,
//     isResending,
//     isVerifySuccess: isSuccess,
//     verifyErrorMsg,
//     resendErrorMsg,
//     resendSuccessMsg,
//     handleResend,
//   };
// }
