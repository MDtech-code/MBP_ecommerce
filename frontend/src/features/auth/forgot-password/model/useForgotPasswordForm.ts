// useForgotPasswordForm.ts — forgot-password form: email value and navigation
// only. Submit, blur, and error logic live in the shared core.

import { useState, useCallback } from "react";
import type { ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useRequestPasswordReset } from "../../api/useAuthMutations";
import { run, forgotPasswordSchema, normalizeEmailField } from "@shared/lib/validators";
import { useAuthFormCore } from "../../model/useAuthFormCore";

type ForgotValues = { email: string };

const validateForgot = (values: ForgotValues) =>
  run(forgotPasswordSchema, { email: values.email });

const validateForgotField = (name: string, values: ForgotValues) =>
  run(forgotPasswordSchema, { [name]: values.email })[name];

export function useForgotPasswordForm() {
  const navigate = useNavigate();
  const { mutate: requestReset, isPending, isError, error } =
    useRequestPasswordReset();

  const [email, setEmail] = useState("");

  const {
    fieldErrors,
    formError,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleSubmit,
    clearClientError,
  } = useAuthFormCore<ForgotValues>({
    values: { email },
    validate: validateForgot,
    validateField: validateForgotField,
    mutation: { isPending, isError, error },
    normalize: normalizeEmailField,
    submit: ({ email: currentEmail }, { onSettled }) =>
      requestReset(
        { email: currentEmail },
        {
          onSettled,
          onSuccess: () => {
            // Pass email in state so sent-confirmation screen can display it.
            // replace: true — back button must not resubmit the form.
            navigate("/forgot-password/sent", {
              state: { email: currentEmail },
              replace: true,
            });
          },
        },
      ),
  });

  const handleChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const { value } = e.target;
      setEmail(value);
      clearClientError("email");
    },
    [clearClientError],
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

// import { useState, useCallback, useRef, useLayoutEffect } from "react";
// import type { ChangeEvent, FocusEvent, FormEvent } from "react";
// import { useNavigate } from "react-router-dom";
// import { useRequestPasswordReset } from "../../api/useAuthMutations";
// import { normalizeError, extractErrors } from "@shared/api";
// import { run, hasErrors, forgotPasswordSchema } from "@shared/lib/validators";
// import type { ClientFieldError } from "@shared/lib/validators/validate";
// import { useCountdown } from "@shared/lib";

// type ClientErrors = Record<string, ClientFieldError>;

// export function useForgotPasswordForm() {
//   const navigate = useNavigate();
//   const { mutate: requestReset, isPending, isError, error } =
//     useRequestPasswordReset();

//   const [email, setEmail] = useState("");
//   const [submitAttempted, setSubmitAttempted] = useState(false);
//   const [clientErrors, setClientErrors] = useState<ClientErrors>({});
//   // A synchronous guard also covers two submits before React rerenders.
//   const submittingRef = useRef(false);
//   const emailRef = useRef(email);
//   const submitAttemptedRef = useRef(submitAttempted);

//   useLayoutEffect(() => {
//     emailRef.current = email;
//     submitAttemptedRef.current = submitAttempted;
//   }, [email, submitAttempted]);

//   const normalized = isError ? normalizeError(error) : null;
//   const { fieldErrors: serverFieldErrors, formError } = extractErrors(normalized);
//   const fieldErrors = { ...clientErrors, ...serverFieldErrors };
//   const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
//     normalized?.rateLimit?.resetAt,
//   );

//   const handleChange = useCallback(
//     (e: ChangeEvent<HTMLInputElement>) => {
//       const { value } = e.target;
//       setEmail(value);

//       if (clientErrors.email) {
//         setClientErrors((prev) => {
//           const next = { ...prev };
//           delete next.email;
//           return next;
//         });
//       }
//     },
//     [clientErrors],
//   );

//   const handleBlur = useCallback((e: FocusEvent<HTMLInputElement>) => {
//     if (!submitAttemptedRef.current) return;

//     const { name } = e.target;
//     const result = run(forgotPasswordSchema, { [name]: emailRef.current });

//     setClientErrors((prev) => {
//       const next = { ...prev };
//       if (result[name]) {
//         next[name] = result[name];
//       } else {
//         delete next[name];
//       }
//       return next;
//     });
//   }, []);

//   const handleSubmit = useCallback(
//     (e: FormEvent<HTMLFormElement>) => {
//       e.preventDefault();
//       if (submittingRef.current || isPending || isRateLimited) return;
//       setSubmitAttempted(true);

//       const currentEmail = emailRef.current;
//       const result = run(forgotPasswordSchema, { email: currentEmail });

//       if (hasErrors(result)) {
//         setClientErrors(result);
//         return;
//       }

//       setClientErrors({});

//       submittingRef.current = true;
//       requestReset(
//         { email: currentEmail },
//         {
//           onSettled: () => {
//             submittingRef.current = false;
//           },
//           onSuccess: () => {
//             // Pass email in state so sent-confirmation screen can display it.
//             // replace: true — back button must not resubmit the form.
//             navigate("/forgot-password/sent", {
//               state: { email: currentEmail },
//               replace: true,
//             });
//           },
//         },
//       );
//     },
//     [requestReset, navigate, isPending, isRateLimited],
//   );

//   return {
//     email,
//     fieldErrors,
//     formError,
//     isPending,
//     isRateLimited,
//     retryCountdown,
//     handleBlur,
//     handleChange,
//     handleSubmit,
//   };
// }
