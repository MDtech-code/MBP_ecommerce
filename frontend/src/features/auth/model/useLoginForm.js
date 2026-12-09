// src/hooks/account/useLoginForm.js
import { useState,useEffect } from "react";
import { useNavigate,useLocation } from "react-router-dom";
import { useLogin, useResendVerification } from "../api/useAuthMutations";
import { normalizeError } from "@shared/api"
import { getCookie, COOKIE_NAMES } from "@shared/lib";
import { run, hasErrors, loginSchema } from "@shared/lib/validators";

export function useLoginForm() {
  const navigate = useNavigate();
  const location = useLocation();
  const { mutate: login, isPending, isError, error,reset } = useLogin();
  const {
    mutate: resendVerification,
    isPending: isResending,
    isSuccess: isResendSuccess,
  } = useResendVerification();


  // ── Flash message (verify-email passenger) ──
  // Snapshot ONCE here, then the wipe effect below clears the history entry —
  // location.state lives in the history entry itself, so it would otherwise
  // survive every refresh and re-show the toast forever.
  const [successMessage] = useState(() => location.state?.message ?? null);

  useEffect(() => {
    if (!location.state?.message) return;
    // replace (not push): the wiped entry takes the old one's place.
    navigate(location.pathname, { replace: true, state: null });
  }, [location.pathname, location.state?.message, navigate]);


  const [form, setForm] = useState({
    email: "",
    password: "",
    remember_me: false,
  });

  // Client-wall errors (0 ms, no server call — saves real throttle buckets).
  const [clientErrors, setClientErrors] = useState({});

  const normalized = isError ? normalizeError(error) : null;

  // Field level errors (email or password individually)
  const fieldErrors = {
    email: normalized?.errors?.fields?.email?.message ?? null,
    password: normalized?.errors?.fields?.password?.message ?? null,
  };

  const formError = normalized?.errors?.non_fields?.message ?? null;
  const formErrorCode = normalized?.errors?.non_fields?.code ?? null;

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: type === "checkbox" ? checked : value,
    }));
    // Typing clears that field's client error immediately.
    setClientErrors((prev) => ({ ...prev, [name]: null }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();

    // ── Client wall: same repair loop as register ──
    const errors = run(loginSchema, form);
    if (hasErrors(errors)) {
      setClientErrors(errors);
      return;
    }

    reset(); // stale server errors die when a new attempt starts
    setClientErrors({});

    login(
      {
        email: form.email,
        password: form.password,
        remember_me: form.remember_me,
      },
      { onSuccess: () => navigate("/profile") },
    );
  };


  // ── Resend from login page ──
  // Cookie passenger first (written at registration), typed email as fallback.
  const handleResend = () => {
    const email =
      getCookie(COOKIE_NAMES.PENDING_VERIFICATION_EMAIL) || form.email;
    if (!email || isResending) return;
    resendVerification({ email });
  };

  // Server errors win per field (register's merge rule).
  const mergedErrors = {
    ...clientErrors,
    ...fieldErrors,
  };

   return {
    form,
    mergedErrors,
    formErrorCode,
    formError,
    successMessage,
    isPending,
    isResending,
    isResendSuccess,
    handleChange,
    handleSubmit,
    handleResend,
  };
}
