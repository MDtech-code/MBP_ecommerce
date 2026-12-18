// features/auth/login/model/useLoginForm.ts — login form: remember-me, the
// flash message, resend, and navigation. Submit, blur, and error logic live
// in the shared core.
import { useState, useCallback, useEffect } from "react";
import type { ChangeEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useLogin } from "../../api/useAuthMutations";
import { getCookie, COOKIE_NAMES, readHistoryState } from "@shared/lib";
import { run, loginSchema, normalizeEmail, normalizeEmailField } from "@shared/lib/validators";
import { useEmailResend } from "../../model/useEmailResend";
import { useAuthFormCore } from "../../model/useAuthFormCore";

// Type alias (not interface) — aliases get implicit index signatures, so the
// object stays assignable where Records are expected. remember_me is the one
// boolean — it lives OUTSIDE the validation wall (run() consumes strings).
export type LoginFormValues = {
  email: string;
  password: string;
  remember_me: boolean;
};

type LoginCredentials = { email: string; password: string };

const credentials = (values: LoginFormValues): LoginCredentials => ({
  email: values.email,
  password: values.password,
});

const validateLogin = (values: LoginFormValues) =>
  run(loginSchema, credentials(values));

const validateLoginField = (name: string, values: LoginFormValues) =>
  run({ [name]: loginSchema[name] }, credentials(values))[name];

export function useLoginForm() {
  const navigate = useNavigate();
  const location = useLocation();

  const { mutate: login, isPending, isError, error, reset } = useLogin();
  const {
    triggerResend,
    isResending,
    isResendSuccess,
    isResendCooldown,
    resendCooldownLabel,
  } = useEmailResend();

  // Envelope opened through the typed reader — react-router's state is `any`.
  const flashMessage =
    readHistoryState<{ message: string }>(location.state).message ?? null;
  const [successMessage] = useState(() => flashMessage);

  useEffect(() => {
    if (!flashMessage) return;
    navigate(location.pathname, { replace: true, state: null });
  }, [location.pathname, flashMessage, navigate]);

  const [form, setForm] = useState<LoginFormValues>({
    email: "",
    password: "",
    remember_me: false,
  });

  const {
    fieldErrors,
    formError,
    formErrorCode,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleSubmit,
    clearClientError,
  } = useAuthFormCore<LoginFormValues>({
    values: form,
    validate: validateLogin,
    validateField: validateLoginField,
    mutation: { isPending, isError, error },
    normalize: normalizeEmailField,
    submit: (values, { onSettled }) => {
      reset(); // stale server errors die when a new attempt starts

      // Variable, not inline literal: the service's JSDoc payload type
      // predates remember_me — a fresh literal would fail the excess-property
      // check; a typed variable passes structurally (extra props allowed).
      const payload = {
        email: values.email,
        password: values.password,
        remember_me: values.remember_me,
      };
      login(payload, {
        onSettled,
        onSuccess: () => {
          navigate("/profile");
        },
      });
    },
  });

  const handleChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const { name, value, type, checked } = e.target;
      setForm((prev) => ({
        ...prev,
        [name]: type === "checkbox" ? checked : value,
      }));
      clearClientError(name);
    },
    [clearClientError],
  );

  const handleResend = useCallback(() => {
    // Cookie passenger first (written at registration), typed email as fallback.
    // NOTE: no reset() on purpose — the page's ORIGINAL banner logic shows
    // the green confirmation via formErrorCode === EMAIL_NOT_VERIFIED.
    const email =
      getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) || normalizeEmail(form.email);
    triggerResend(email);
  }, [triggerResend, form.email]);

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
// // features/auth/login/model/useLoginForm.ts — login form state machine:
// // client validation, server errors merged over client errors, rate-limit
// // countdown, flash message, resend via the shared useEmailResend mission.
// import { useState, useCallback, useRef, useLayoutEffect, useEffect } from "react";
// import type { ChangeEvent, FocusEvent, FormEvent } from "react";
// import { useLocation, useNavigate } from "react-router-dom";
// import { useLogin } from "../../api/useAuthMutations";
// import { normalizeError, extractErrors } from "@shared/api";
// import { getCookie, COOKIE_NAMES, useCountdown, readHistoryState } from "@shared/lib";
// import { run, hasErrors, loginSchema } from "@shared/lib/validators";
// import type { ClientFieldError } from "@shared/lib/validators/validate";
// import { useEmailResend } from "../../model/useEmailResend";

// // Type alias (not interface) — aliases get implicit index signatures, so the
// // object stays assignable where Records are expected. remember_me is the one
// // boolean — it lives OUTSIDE the validation wall (run() consumes strings).
// export type LoginFormValues = {
//   email: string;
//   password: string;
//   remember_me: boolean;
// };

// type ClientErrors = Record<string, ClientFieldError>;

// export function useLoginForm() {
//   const navigate = useNavigate();
//   const location = useLocation();

//   const { mutate: login, isPending, isError, error, reset } = useLogin();
//   const {
//     triggerResend,
//     isResending,
//     isResendSuccess,
//     isResendCooldown,
//     resendCooldownLabel,
//   } = useEmailResend();

//     // Envelope opened through the typed reader — react-router's state is `any`.
//   const flashMessage =readHistoryState<{ message: string }>(location.state).message ?? null;
//   const [successMessage] = useState(() => flashMessage);

//   useEffect(() => {
//     if (!flashMessage) return;
//     navigate(location.pathname, { replace: true, state: null });
//   }, [location.pathname, flashMessage, navigate]);

//   const [form, setForm] = useState<LoginFormValues>({
//     email: "",
//     password: "",
//     remember_me: false,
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

//   // extractErrors does the splitting — no hand-chained access paths.
//   const {
//     fieldErrors: serverFieldErrors,
//     formError,
//     formErrorCode,
//   } = extractErrors(normalized);

//   // Client errors first, server errors win per field (register's merge rule).
//   const fieldErrors = { ...clientErrors, ...serverFieldErrors };

//   // 429 truth: the login wall's meta.rateLimit.resetAt flows through
//   // normalizeError and drives the submit-button countdown.
//   const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
//     normalized?.rateLimit?.resetAt,
//   );

//   const handleChange = useCallback((e: ChangeEvent<HTMLInputElement>) => {
//     const { name, value, type, checked } = e.target;

//     setForm((prev) => ({ ...prev, [name]: type === "checkbox" ? checked : value }));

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
//     const fieldSchema = { [name]: loginSchema[name] };
//     // run() consumes strings only — feed it the string pair, not the boolean.
//     const result = run(fieldSchema, {
//       email: currentForm.email,
//       password: currentForm.password,
//     });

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
//       // run() consumes strings only — remember_me stays out of the wall.
//       const result = run(loginSchema, {
//         email: currentForm.email,
//         password: currentForm.password,
//       });

//       if (hasErrors(result)) {
//         setClientErrors(result);
//         return;
//       }

//       setClientErrors({});
//       reset(); // stale server errors die when a new attempt starts

//       submittingRef.current = true;
//       // Variable, not inline literal: the service's JSDoc payload type
//       // predates remember_me — a fresh literal would fail the excess-property
//       // check; a typed variable passes structurally (extra props allowed).
//       const payload = {
//         email: currentForm.email,
//         password: currentForm.password,
//         remember_me: currentForm.remember_me,
//       };
//       login(payload, {
//         onSettled: () => {
//           submittingRef.current = false;
//         },
//         onSuccess: () => {
//           navigate("/profile");
//         },
//       });
//     },
//     [login, navigate, isPending, isRateLimited, reset],
//   );

//   const handleResend = useCallback(() => {
//     // Cookie passenger first (written at registration), typed email as fallback.
//     // NOTE: no reset() on purpose — the page's ORIGINAL banner logic shows
//     // the green confirmation via formErrorCode === EMAIL_NOT_VERIFIED.
//     const email =
//       getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) || formRef.current.email;
//     triggerResend(email);
//   }, [triggerResend]);

//   return {
//     form,
//     fieldErrors,
//     formError,
//     formErrorCode,
//     successMessage,
//     isPending,
//     isResending,
//     isResendSuccess,
//     isResendCooldown,
//     resendCooldownLabel,
//     isRateLimited,
//     retryCountdown,
//     handleBlur,
//     handleChange,
//     handleSubmit,
//     handleResend,
//   };
// }