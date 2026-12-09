// src/hooks/account/useLoginForm.js
import { useState,useCallback, useRef, useLayoutEffect,useEffect } from "react";
import { useNavigate,useLocation } from "react-router-dom";
import { useLogin } from "../api/useAuthMutations";
import { normalizeError,extractErrors } from "@shared/api"
import { getCookie, COOKIE_NAMES,useCountdown } from "@shared/lib";
import { run, hasErrors, loginSchema } from "@shared/lib/validators";
import {useResendWithCooldown} from "./useResendWithCooldown"

export function useLoginForm() {
  const navigate = useNavigate();
  const location = useLocation();

  const { mutate: login, isPending, isError, error,reset } = useLogin();
   const {
    triggerResend,
    isResending,
    isResendSuccess,
    isResendCooldown,
    resendCooldownLabel,
  } = useResendWithCooldown();
  // const { mutate: resendVerification,isPending: isResending,isSuccess: isResendSuccess} = useResendVerification();
  // const [resendUnlockAt, setResendUnlockAt] = useState(null);
  // const { isActive: isResendCooldown, formatted: resendCooldownLabel } =
  //   useCountdown(resendUnlockAt);


  // ── Flash message (verify-email passenger) ──
  // Snapshot ONCE, then the wipe effect clears the history entry —
  // location.state lives in the entry itself and survives refresh otherwise.
  const [successMessage] = useState(() => location.state?.message ?? null);

  useEffect(() => {
    if (!location.state?.message) return;
    navigate(location.pathname, { replace: true, state: null });
  }, [location.pathname, location.state?.message, navigate]);


  const [form, setForm] = useState({
    email: "",
    password: "",
    remember_me: false,
  });

  const [submitAttempted, setSubmitAttempted] = useState(false);
  const [clientErrors, setClientErrors] = useState({});


  // A synchronous guard also covers two submits before React rerenders.
  const submittingRef = useRef(false);
  const formRef = useRef(form);
  const submitAttemptedRef = useRef(submitAttempted);


  useLayoutEffect(() => {
    formRef.current = form;
    submitAttemptedRef.current = submitAttempted;
  }, [form, submitAttempted]);

  const normalized = isError ? normalizeError(error) : null;

  
  const {
    fieldErrors: serverFieldErrors,
    formError,
    formErrorCode,
  } = extractErrors(normalized);



   const fieldErrors = { ...clientErrors, ...serverFieldErrors };


   const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
    normalized?.rateLimit?.resetAt,
  );

 const handleChange = useCallback((e) => {
    const { name, value, type, checked } = e.target;

    setForm((prev) => ({ ...prev, [name]: type === "checkbox" ? checked : value }));

    if (clientErrors[name]) {
      setClientErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  }, [clientErrors]);

  const handleBlur = useCallback((e) => {
    if (!submitAttemptedRef.current) return;

    const { name } = e.target;
    const currentForm = formRef.current;
    const schema = loginSchema;
    const fieldSchema = { [name]: schema[name] };
    const result = run(fieldSchema, currentForm);

    setClientErrors((prev) => {
      const next = { ...prev };
      if (result[name]) {
        next[name] = result[name];
      } else {
        delete next[name];
      }
      return next;
    });
  }, []);

  const handleSubmit = useCallback(
    (e) => {
      e.preventDefault();
      if (submittingRef.current || isPending || isRateLimited) return;
      setSubmitAttempted(true);

      const currentForm = formRef.current;
      const result = run(loginSchema, currentForm);

      if (hasErrors(result)) {
        setClientErrors(result);
        return;
      }

      setClientErrors({});
      reset(); // stale server errors die when a new attempt starts

      submittingRef.current = true;
      login(
        {
          email: currentForm.email,
          password: currentForm.password,
          remember_me: currentForm.remember_me,
        },
        {
          onSettled: () => {
            submittingRef.current = false;
          },
          onSuccess: () => {
            navigate("/profile");
          },
        },
      );
    },
    [login, navigate, isPending, isRateLimited, reset],
  );

  //   const handleResend = useCallback(() => {
  //   // Cookie passenger first (written at registration), typed email as fallback.
  //   // NOTE: no reset() here on purpose — the page's ORIGINAL banner logic
  //   // shows the green confirmation via formErrorCode === EMAIL_NOT_VERIFIED,
  //   // which needs the login error to stay alive until the user leaves.
  //   const email =
  //     getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) || formRef.current.email;
  //   if (!email || isResending || isResendCooldown) return;

  //   resendVerification(
  //     { email },
  //     {
  //       onSuccess: () => {
  //         // Politeness window: one send per minute — the server's
  //         // resend_verification wall (3/hour) stays the real wall behind it.
  //         setResendUnlockAt(new Date(Date.now() + 60 * 1000).toISOString());
  //       },
  //       onError: (err) => {
  //         // 429 → the button counts down to the SERVER's unlock time
  //         // (meta.rateLimit.resetAt), so clicks can never burn the bucket.
  //         const resetAt = err?.response?.data?.meta?.rateLimit?.resetAt;
  //         if (err?.response?.status === 429 && typeof resetAt === "string") {
  //           setResendUnlockAt(resetAt);
  //         }
  //       },
  //     },
  //   );
  // }, [isResending, isResendCooldown, resendVerification]);
    const handleResend = useCallback(() => {
    // Cookie passenger first, typed email as fallback.
    // NOTE: no reset() on purpose — the page's ORIGINAL banner logic shows
    // the green confirmation via formErrorCode === EMAIL_NOT_VERIFIED.
    const email =
      getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) || formRef.current.email;
    triggerResend(email);
  }, [triggerResend]);

    return {
    form,
    fieldErrors,
    formError,
    formErrorCode,
    successMessage,
    isPending,
    isResending,
    isResendSuccess,
    isResendCooldown,
    resendCooldownLabel,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleChange,
    handleSubmit,
    handleResend,
  };
}
