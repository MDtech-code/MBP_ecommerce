// useResetPasswordForm.ts — reset-password form: token gate, values and
// navigation only. Submit, blur, and error logic live in the shared core.

import { useState, useCallback } from "react";
import type { ChangeEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useConfirmPasswordReset } from "../../api/useAuthMutations";
import { run, resetPasswordSchema } from "@shared/lib/validators";
import { useAuthFormCore } from "../../model/useAuthFormCore";

export type ResetFormValues = {
  password: string;
  confirm_password: string;
};

// confirm_password depends on password, so validation always gets both fields.
const validateReset = (values: ResetFormValues) =>
  run(resetPasswordSchema(values), values);

const validateResetField = (name: string, values: ResetFormValues) => {
  const schema = resetPasswordSchema(values);
  return run({ [name]: schema[name] }, values)[name];
};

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

  const {
    fieldErrors,
    formError,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleSubmit,
    clearClientError,
  } = useAuthFormCore<ResetFormValues>({
    values: fields,
    validate: validateReset,
    validateField: validateResetField,
    mutation: { isPending, isError, error },
    isBlocked: tokenMissing,
    submit: (values, { onSettled }) =>
      confirmReset(
        {
          token,
          password: values.password,
          confirm_password: values.confirm_password,
        },
        {
          onSettled,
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
      ),
  });

  const handleChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const { name, value } = e.target;
      setFields((prev) => ({ ...prev, [name]: value }));
      clearClientError(name);
    },
    [clearClientError],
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

// import { useState, useCallback, useRef, useLayoutEffect } from "react";
// import type { ChangeEvent, FocusEvent, FormEvent } from "react";
// import { useNavigate, useSearchParams } from "react-router-dom";
// import { useConfirmPasswordReset } from "../../api/useAuthMutations";
// import { normalizeError, extractErrors } from "@shared/api";
// import { run, hasErrors, resetPasswordSchema } from "@shared/lib/validators";
// import type { ClientFieldError } from "@shared/lib/validators/validate";
// import { useCountdown } from "@shared/lib";

// export type ResetFormValues = {
//   password: string;
//   confirm_password: string;
// };

// type ClientErrors = Record<string, ClientFieldError>;

// export function useResetPasswordForm() {
//   const navigate = useNavigate();
//   const [searchParams] = useSearchParams();
//   const token = searchParams.get("token") ?? "";
//   const tokenMissing = !token;

//   const { mutate: confirmReset, isPending, isError, error } =
//     useConfirmPasswordReset();

//   const [fields, setFields] = useState<ResetFormValues>({
//     password: "",
//     confirm_password: "",
//   });
//   const [submitAttempted, setSubmitAttempted] = useState(false);
//   const [clientErrors, setClientErrors] = useState<ClientErrors>({});
//   // A synchronous guard also covers two submits before React rerenders.
//   const submittingRef = useRef(false);
//   const fieldsRef = useRef(fields);
//   const submitAttemptedRef = useRef(submitAttempted);

//   useLayoutEffect(() => {
//     fieldsRef.current = fields;
//     submitAttemptedRef.current = submitAttempted;
//   }, [fields, submitAttempted]);

//   const normalized = isError ? normalizeError(error) : null;
//   const { fieldErrors: serverFieldErrors, formError } = extractErrors(normalized);
//   const fieldErrors = { ...clientErrors, ...serverFieldErrors };
//   const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
//     normalized?.rateLimit?.resetAt,
//   );

//   const handleChange = useCallback(
//     (e: ChangeEvent<HTMLInputElement>) => {
//       const { name, value } = e.target;
//       setFields((prev) => ({ ...prev, [name]: value }));

//       if (clientErrors[name]) {
//         setClientErrors((prev) => {
//           const next = { ...prev };
//           delete next[name];
//           return next;
//         });
//       }
//     },
//     [clientErrors],
//   );

//   const handleBlur = useCallback((e: FocusEvent<HTMLInputElement>) => {
//     if (!submitAttemptedRef.current) return;

//     const { name } = e.target;
//     const currentFields = fieldsRef.current;
//     const schema = resetPasswordSchema(currentFields);
//     const result = run({ [name]: schema[name] }, currentFields);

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
//       if (submittingRef.current || isPending || isRateLimited || tokenMissing)
//         return;
//       setSubmitAttempted(true);

//       const currentFields = fieldsRef.current;
//       const schema = resetPasswordSchema(currentFields);
//       const result = run(schema, currentFields);

//       if (hasErrors(result)) {
//         setClientErrors(result);
//         return;
//       }

//       setClientErrors({});

//       submittingRef.current = true;
//       confirmReset(
//         {
//           token,
//           password: currentFields.password,
//           confirm_password: currentFields.confirm_password,
//         },
//         {
//           onSettled: () => {
//             submittingRef.current = false;
//           },
//           onSuccess: () => {
//             // LoginPage renders successMessage as a success Toast.
//             // replace: true — back button must not resubmit the form.
//             navigate("/login", {
//               state: {
//                 successMessage:
//                   "Password reset successfully. You can now log in.",
//               },
//               replace: true,
//             });
//           },
//         },
//       );
//     },
//     [confirmReset, navigate, token, tokenMissing, isPending, isRateLimited],
//   );

//   return {
//     fields,
//     fieldErrors,
//     formError,
//     isPending,
//     isRateLimited,
//     retryCountdown,
//     handleBlur,
//     handleChange,
//     handleSubmit,
//     tokenMissing,
//   };
// }
