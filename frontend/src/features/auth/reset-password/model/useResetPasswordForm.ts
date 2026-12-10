// useResetPasswordForm.ts — reset-password form state machine: token from
// URL query, client validation via shared schema, server errors merged over
// client errors, rate-limit countdown, navigation. Mirrors useRegisterForm.

import { useState, useCallback, useRef, useLayoutEffect } from "react";
import type { ChangeEvent, FocusEvent, FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useConfirmPasswordReset } from "../../api/useAuthMutations";
import { normalizeError, extractErrors } from "@shared/api";
import { run, hasErrors, resetPasswordSchema } from "@shared/lib/validators";
import type { ClientFieldError } from "@shared/lib/validators/validate";
import { useCountdown } from "@shared/lib";

export type ResetFormValues = {
  password: string;
  confirm_password: string;
};

type ClientErrors = Record<string, ClientFieldError>;

export function useResetPasswordForm() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const tokenMissing = !token;

  const { mutate: confirmReset, isPending, isError, error } =
    useConfirmPasswordReset();

  const [fields, setFields] = useState<ResetFormValues>({
    password: "",
    confirm_password: "",
  });
  const [submitAttempted, setSubmitAttempted] = useState(false);
  const [clientErrors, setClientErrors] = useState<ClientErrors>({});
  // A synchronous guard also covers two submits before React rerenders.
  const submittingRef = useRef(false);
  const fieldsRef = useRef(fields);
  const submitAttemptedRef = useRef(submitAttempted);

  useLayoutEffect(() => {
    fieldsRef.current = fields;
    submitAttemptedRef.current = submitAttempted;
  }, [fields, submitAttempted]);

  const normalized = isError ? normalizeError(error) : null;
  const { fieldErrors: serverFieldErrors, formError } = extractErrors(normalized);
  const fieldErrors = { ...clientErrors, ...serverFieldErrors };
  const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
    normalized?.rateLimit?.resetAt,
  );

  const handleChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const { name, value } = e.target;
      setFields((prev) => ({ ...prev, [name]: value }));

      if (clientErrors[name]) {
        setClientErrors((prev) => {
          const next = { ...prev };
          delete next[name];
          return next;
        });
      }
    },
    [clientErrors],
  );

  const handleBlur = useCallback((e: FocusEvent<HTMLInputElement>) => {
    if (!submitAttemptedRef.current) return;

    const { name } = e.target;
    const currentFields = fieldsRef.current;
    const schema = resetPasswordSchema(currentFields);
    const result = run({ [name]: schema[name] }, currentFields);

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
      if (submittingRef.current || isPending || isRateLimited || tokenMissing)
        return;
      setSubmitAttempted(true);

      const currentFields = fieldsRef.current;
      const schema = resetPasswordSchema(currentFields);
      const result = run(schema, currentFields);

      if (hasErrors(result)) {
        setClientErrors(result);
        return;
      }

      setClientErrors({});

      submittingRef.current = true;
      confirmReset(
        {
          token,
          password: currentFields.password,
          confirm_password: currentFields.confirm_password,
        },
        {
          onSettled: () => {
            submittingRef.current = false;
          },
          onSuccess: () => {
            // LoginPage renders successMessage as a success Toast.
            // replace: true — back button must not resubmit the form.
            navigate("/login", {
              state: {
                successMessage:
                  "Password reset successfully. You can now log in.",
              },
              replace: true,
            });
          },
        },
      );
    },
    [confirmReset, navigate, token, tokenMissing, isPending, isRateLimited],
  );

  return {
    fields,
    fieldErrors,
    formError,
    isPending,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleChange,
    handleSubmit,
    tokenMissing,
  };
}
// // src/hooks/account/useResetPasswordForm.js

// import { useState } from "react";
// import { useNavigate, useSearchParams } from "react-router-dom";
// import { useConfirmPasswordReset } from "../api/useAuthMutations";
// import { normalizeError } from "@shared/api"

// /**
//  * useResetPasswordForm
//  *
//  * Owns all state and logic for the ResetPassword page.
//  * Reads the reset token from the URL query parameter:
//  *   /reset-password?token=uuid-from-email
//  *
//  * On success navigates to /login with a success message in location.state
//  * so the login page can display a "password reset successfully" banner.
//  *
//  * If the token is missing from the URL the form renders an error state
//  * immediately without attempting any API call.
//  */
// export function useResetPasswordForm() {
//   const navigate = useNavigate();
//   const [searchParams] = useSearchParams();
//   const token = searchParams.get("token") ?? "";

//   const { mutate, isPending, isError, error } = useConfirmPasswordReset();

//   const [fields, setFields] = useState({
//     password: "",
//     confirm_password: "",
//   });

//   function handleChange(e) {
//     const { name, value } = e.target;
//     setFields((prev) => ({ ...prev, [name]: value }));
//   }

//   const normalized = isError ? normalizeError(error) : null;

//  const passwordError = normalized?.errors?.fields?.password?.message ?? null;

 
// const confirmPasswordError =
//   normalized?.errors?.fields?.confirm_password?.message ?? null;
//   // Token errors come as non_field_errors from backend
//   // e.g. "Invalid or expired token."
 
// const formError =
//   normalized?.errors?.non_fields?.message ?? normalized?.message ?? null;

//   // Token missing from URL — do not even attempt submission
//   const tokenMissing = !token;

//   function handleSubmit(e) {
//     e.preventDefault();

//     if (tokenMissing) return;

//     mutate(
//       {
//         token,
//         password: fields.password,
//         confirm_password: fields.confirm_password,
//       },
//       {
//         onSuccess: () => {
//           navigate("/login", {
//             state: {
//               successMessage:
//                 "Password reset successfully. You can now log in.",
//             },
//             replace: true,
//           });
//         },
//       },
//     );
//   }

//   return {
//     fields,
//     handleChange,
//     handleSubmit,
//     isPending,
//     isError,
//     passwordError,
//     confirmPasswordError,
//     formError,
//     tokenMissing,
//   };
// }