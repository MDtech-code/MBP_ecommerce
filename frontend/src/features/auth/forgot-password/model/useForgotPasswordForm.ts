// useForgotPasswordForm.ts — forgot-password form state machine: client
// validation via shared schema, server errors merged over client errors,
// rate-limit countdown, navigation. Mirrors useRegisterForm.

import { useState, useCallback, useRef, useLayoutEffect } from "react";
import type { ChangeEvent, FocusEvent, FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useRequestPasswordReset } from "../../api/useAuthMutations";
import { normalizeError, extractErrors } from "@shared/api";
import { run, hasErrors, forgotPasswordSchema } from "@shared/lib/validators";
import type { ClientFieldError } from "@shared/lib/validators/validate";
import { useCountdown } from "@shared/lib";

type ClientErrors = Record<string, ClientFieldError>;

export function useForgotPasswordForm() {
  const navigate = useNavigate();
  const { mutate: requestReset, isPending, isError, error } =
    useRequestPasswordReset();

  const [email, setEmail] = useState("");
  const [submitAttempted, setSubmitAttempted] = useState(false);
  const [clientErrors, setClientErrors] = useState<ClientErrors>({});
  // A synchronous guard also covers two submits before React rerenders.
  const submittingRef = useRef(false);
  const emailRef = useRef(email);
  const submitAttemptedRef = useRef(submitAttempted);

  useLayoutEffect(() => {
    emailRef.current = email;
    submitAttemptedRef.current = submitAttempted;
  }, [email, submitAttempted]);

  const normalized = isError ? normalizeError(error) : null;
  const { fieldErrors: serverFieldErrors, formError } = extractErrors(normalized);
  const fieldErrors = { ...clientErrors, ...serverFieldErrors };
  const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
    normalized?.rateLimit?.resetAt,
  );

  const handleChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const { value } = e.target;
      setEmail(value);

      if (clientErrors.email) {
        setClientErrors((prev) => {
          const next = { ...prev };
          delete next.email;
          return next;
        });
      }
    },
    [clientErrors],
  );

  const handleBlur = useCallback((e: FocusEvent<HTMLInputElement>) => {
    if (!submitAttemptedRef.current) return;

    const { name } = e.target;
    const result = run(forgotPasswordSchema, { [name]: emailRef.current });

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
    (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      if (submittingRef.current || isPending || isRateLimited) return;
      setSubmitAttempted(true);

      const currentEmail = emailRef.current;
      const result = run(forgotPasswordSchema, { email: currentEmail });

      if (hasErrors(result)) {
        setClientErrors(result);
        return;
      }

      setClientErrors({});

      submittingRef.current = true;
      requestReset(
        { email: currentEmail },
        {
          onSettled: () => {
            submittingRef.current = false;
          },
          onSuccess: () => {
            // Pass email in state so sent-confirmation screen can display it.
            // replace: true — back button must not resubmit the form.
            navigate("/forgot-password/sent", {
              state: { email: currentEmail },
              replace: true,
            });
          },
        },
      );
    },
    [requestReset, navigate, isPending, isRateLimited],
  );

  return {
    email,
    fieldErrors,
    formError,
    isPending,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleChange,
    handleSubmit,
  };
}
// // src/hooks/account/useForgotPasswordForm.js

// import { useState } from "react";
// import { useNavigate } from "react-router-dom";
// import { useRequestPasswordReset } from "../api/useAuthMutations";
// import { normalizeError } from "@shared/api";

// /**
//  * useForgotPasswordForm
//  *
//  * Owns all state and logic for the ForgotPassword page.
//  * After a successful submission navigates to /forgot-password/sent
//  * so user sees a confirmation screen without a separate route entry —
//  * we pass the submitted email via location.state so the confirmation
//  * message can display it.
//  *
//  * Backend always returns the same success message regardless of whether
//  * the email is registered — this is intentional security behavior to
//  * prevent email enumeration. We never tell the user the email was not found.
//  */
// export function useForgotPasswordForm() {
//   const navigate = useNavigate();
//   const { mutate, isPending, isError, isSuccess, error } =
//     useRequestPasswordReset();

//   const [email, setEmail] = useState("");

//  const emailError = isError
//    ? (normalizeError(error).errors?.fields?.email?.message ?? null)
//    : null;

//   // Non-field errors from backend (rate limit message, etc.)
//   const formError = isError
//     ? (normalizeError(error).errors?.non_fields?.message ??
//       normalizeError(error).message ??
//       null)
//     : null;

//   function handleEmailChange(e) {
//     setEmail(e.target.value);
//   }

//   function handleSubmit(e) {
//     e.preventDefault();

//     mutate(
//       { email },
//       {
//         onSuccess: () => {
//           // Pass email in state so sent-confirmation screen can display it
//           navigate("/forgot-password/sent", {
//             state: { email },
//             replace: true,
//           });
//         },
//       },
//     );
//   }

//   return {
//     email,
//     handleEmailChange,
//     handleSubmit,
//     isPending,
//     isError,
//     isSuccess,
//     emailError,
//     formError,
//   };
// }