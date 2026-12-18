// useRegisterForm.ts — register form: values and navigation only. Submit,
// blur, and error logic live in the shared core (../../model/useAuthFormCore).

import { useState, useCallback } from "react";
import type { ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useRegister } from "@features/auth";
import { ErrorCode } from "@shared/api";
import { run, registerSchema, normalizeEmailField } from "@shared/lib/validators";
import { useAuthFormCore } from "../../model/useAuthFormCore";

export type RegisterFormValues = {
  full_name: string;
  email: string;
  password: string;
  confirm_password: string;
};

// Pure functions of the values, defined once so the core can reuse them.
const validateRegister = (values: RegisterFormValues) =>
  run(registerSchema(values), values);

const validateRegisterField = (name: string, values: RegisterFormValues) => {
  const schema = registerSchema(values);
  return run({ [name]: schema[name] }, values)[name];
};

export function useRegisterForm() {
  const navigate = useNavigate();
  const { mutate: register, isPending, isError, error } = useRegister();

  const [form, setForm] = useState<RegisterFormValues>({
    full_name: "",
    email: "",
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
  } = useAuthFormCore<RegisterFormValues>({
    values: form,
    validate: validateRegister,
    validateField: validateRegisterField,
    mutation: { isPending, isError, error },
    normalize: normalizeEmailField,
    submit: (values, { onSettled }) =>
      register(values, {
        onSettled,
        onSuccess: () => {
          navigate("/verify-email");
        },
      }),
  });

  const handleChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const { name, value } = e.target;
      setForm((prev) => ({ ...prev, [name]: value }));
      clearClientError(name);
    },
    [clearClientError],
  );

  return {
    form,
    fieldErrors,
    formError,
    isPending,
    ErrorCode,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleChange,
    handleSubmit,
  };
}
// // useRegisterForm.ts — register form state machine: client validation,
// // server errors merged over client errors, rate-limit countdown, navigation.

// import { useState, useCallback, useRef, useLayoutEffect } from "react";
// import type { ChangeEvent, FocusEvent, FormEvent } from "react";
// import { useNavigate } from "react-router-dom";
// import { useRegister } from "@features/auth";
// import { normalizeError, extractErrors, ErrorCode } from "@shared/api";
// import { run, hasErrors, registerSchema } from "@shared/lib/validators";
// import type { ClientFieldError } from "@shared/lib/validators/validate";
// import { useCountdown } from "@shared/lib";

// export type RegisterFormValues = {
//   full_name: string;
//   email: string;
//   password: string;
//   confirm_password: string;
// };

// type ClientErrors = Record<string, ClientFieldError>;

// export function useRegisterForm() {
//   const navigate = useNavigate();
//   const { mutate: register, isPending, isError, error } = useRegister();

//   const [form, setForm] = useState<RegisterFormValues>({
//     full_name: "",
//     email: "",
//     password: "",
//     confirm_password: "",
//   });

//   const [submitAttempted, setSubmitAttempted] = useState(false);
//   const [clientErrors, setClientErrors] = useState<ClientErrors>({});
//   // A synchronous guard also covers two submits before React rerenders.
//   const submittingRef = useRef(false);
//   const formRef = useRef(form);
//   const submitAttemptedRef = useRef(submitAttempted);

//   useLayoutEffect(() => {
//     formRef.current = form;
//     submitAttemptedRef.current = submitAttempted;
//   }, [form, submitAttempted]);

//   const normalized = isError ? normalizeError(error) : null;

//   const { fieldErrors: serverFieldErrors, formError } = extractErrors(normalized);
//   const fieldErrors = { ...clientErrors, ...serverFieldErrors };
//   const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
//     normalized?.rateLimit?.resetAt,
//   );

//   const handleChange = useCallback((e: ChangeEvent<HTMLInputElement>) => {
//     const { name, value } = e.target;

//     setForm((prev) => ({ ...prev, [name]: value }));

//     if (clientErrors[name]) {
//       setClientErrors((prev) => {
//         const next = { ...prev };
//         delete next[name];
//         return next;
//       });
//     }
//   }, [clientErrors]);

//   const handleBlur = useCallback((e: FocusEvent<HTMLInputElement>) => {
//     if (!submitAttemptedRef.current) return;

//     const { name } = e.target;
//     const currentForm = formRef.current;
//     const schema = registerSchema(currentForm);
//     const fieldSchema = { [name]: schema[name] };
//     const result = run(fieldSchema, currentForm);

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
//       const currentForm = formRef.current;
//       const schema = registerSchema(currentForm);
//       const result = run(schema, currentForm);

//       if (hasErrors(result)) {
//         setClientErrors(result);
//         return;
//       }

//       setClientErrors({});

//       submittingRef.current = true;
//       register(currentForm, {
//         onSettled: () => {
//           submittingRef.current = false;
//         },
//         onSuccess: () => {
//           navigate("/verify-email");
//         },
//       });
//     },
//     [register, navigate, isPending, isRateLimited],
//   );

//   return {
//     form,
//     fieldErrors,
//     formError,
//     isPending,
//     ErrorCode,
//     isRateLimited,
//     retryCountdown,
//     handleBlur,
//     handleChange,
//     handleSubmit,
//   };
// }