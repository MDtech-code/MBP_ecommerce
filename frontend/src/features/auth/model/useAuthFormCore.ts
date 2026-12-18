// useAuthFormCore.ts — the shared core of the auth forms. Owns: the
// submit-attempted flag, client errors, the double-submit guard, ref mirrors,
// blur re-validation, server-error merge, and the rate-limit countdown.
// Does NOT own: value state, schemas, navigation, or form-specific extras
// (remember-me, flash message, resend). Each form supplies those itself.

import { useState, useCallback, useRef, useLayoutEffect } from "react";
import type { FocusEvent, FormEvent } from "react";
import { normalizeError, extractErrors } from "@shared/api";
import { useCountdown } from "@shared/lib";
import { hasErrors } from "@shared/lib/validators";
import type { ClientFieldError } from "@shared/lib/validators/validate";

type ClientErrors = Record<string, ClientFieldError>;

interface UseAuthFormCoreArgs<V extends object> {
  values: V;
  // Full-form validation. Returns field errors; an empty object means valid.
  validate: (values: V) => ClientErrors;
  // Single-field validation for blur. Returns undefined when the field is valid.
  validateField: (name: string, values: V) => ClientFieldError | undefined;
  mutation: { isPending: boolean; isError: boolean; error: unknown };
  // Fires the request. The form adds its own onSuccess and must pass onSettled.
  submit: (values: V, callbacks: { onSettled: () => void }) => void;
  // Extra gate, e.g. reset-password without a token.
  isBlocked?: boolean;
  // Cleans values once before validate() and submit(), e.g. the email.
  normalize?: (values: V) => V;
}

export function useAuthFormCore<V extends object>({
  values,
  validate,
  validateField,
  mutation,
  submit,
  isBlocked = false,
  normalize,
}: UseAuthFormCoreArgs<V>) {
  const [submitAttempted, setSubmitAttempted] = useState(false);
  const [clientErrors, setClientErrors] = useState<ClientErrors>({});

  // A synchronous guard also covers two submits before React rerenders.
  const submittingRef = useRef(false);
  const valuesRef = useRef(values);
  const submitAttemptedRef = useRef(submitAttempted);

  useLayoutEffect(() => {
    valuesRef.current = values;
    submitAttemptedRef.current = submitAttempted;
  }, [values, submitAttempted]);

  const normalized = mutation.isError ? normalizeError(mutation.error) : null;

  const { fieldErrors: serverFieldErrors, formError, formErrorCode } =
    extractErrors(normalized);
  // Client errors first; server errors win per field.
  const fieldErrors = { ...clientErrors, ...serverFieldErrors };

  const { isActive: isRateLimited, formatted: retryCountdown } = useCountdown(
    normalized?.rateLimit?.resetAt,
  );

  const clearClientError = useCallback((name: string) => {
    setClientErrors((prev) => {
      if (!prev[name]) return prev;
      const next = { ...prev };
      delete next[name];
      return next;
    });
  }, []);

  const handleBlur = useCallback(
    (e: FocusEvent<HTMLInputElement>) => {
      if (!submitAttemptedRef.current) return;

      const { name } = e.target;
      const result = validateField(name, valuesRef.current);

      setClientErrors((prev) => {
        const next = { ...prev };
        if (result) {
          next[name] = result;
        } else {
          delete next[name];
        }
        return next;
      });
    },
    [validateField],
  );

  const handleSubmit = useCallback(
    (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      if (submittingRef.current || mutation.isPending || isRateLimited || isBlocked)
        return;
      setSubmitAttempted(true);

      const currentValues = normalize
        ? normalize(valuesRef.current)
        : valuesRef.current;
      const result = validate(currentValues);

      if (hasErrors(result)) {
        setClientErrors(result);
        return;
      }

      setClientErrors({});

      submittingRef.current = true;
      submit(currentValues, {
        onSettled: () => {
          submittingRef.current = false;
        },
      });
    },
    [validate, submit, normalize, mutation.isPending, isRateLimited, isBlocked],
  );

  return {
    fieldErrors,
    formError,
    formErrorCode,
    isRateLimited,
    retryCountdown,
    handleBlur,
    handleSubmit,
    clearClientError,
  };
}