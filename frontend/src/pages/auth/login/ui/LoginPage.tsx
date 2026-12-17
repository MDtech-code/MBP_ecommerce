// src/pages/auth/login/ui/LoginPage.tsx — fields from one array, one submit
// path; error treatment: green toast on resend success, banner otherwise.
import { Mail, Lock } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Link } from "react-router-dom";

import { FormInput, Toast, AlertBanner } from "@shared/ui";

import { SocialLogin } from "@features/auth";
import { useLoginForm } from "@features/auth";
import type { LoginFormValues } from "@features/auth";
import { ErrorCode } from "@shared/api";
import { AuthPageHeader } from "@widgets/auth";

interface LoginField {
  // Subset of the form's keys: only the two string fields render through
  // the map — form[name] below stays string for FormInput's value prop.
  name: Extract<keyof LoginFormValues, "email" | "password">;
  placeholder: string;
  icon: LucideIcon;
  type: string;
}

const formFields: LoginField[] = [
  { name: "email", placeholder: "Email address", icon: Mail, type: "email" },
  { name: "password", placeholder: "Password", icon: Lock, type: "password" },
];

export default function Login() {
  const {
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
  } = useLoginForm();

  return (
    <div>
      <AuthPageHeader
        title="Hello Again!"
        subtitle="Login to manage your account"
      />

      {/* Flash: "Email verified..." — snapshot + wipe live in the hook */}
      {successMessage && <Toast type="success">{successMessage}</Toast>}

      {/* Resend success: toast owns the moment; otherwise the persistent
          error banner carries the resend button (original treatment) */}
      {isResendSuccess && formErrorCode === ErrorCode.EMAIL_NOT_VERIFIED ? (
        <Toast type="success">
          Verification email sent. Please check your inbox.
        </Toast>
      ) : formError && !isResending ? (
        <AlertBanner type="error" className="mt-4">
          <p>{formError}</p>
          {formErrorCode === ErrorCode.EMAIL_NOT_VERIFIED && (
            <button
              type="button"
              onClick={handleResend}
              disabled={isResending || isResendCooldown}
              className="mt-2 min-h-11 py-1 text-xs font-bold underline
                         text-red-700 dark:text-red-400
                         hover:text-red-900 dark:hover:text-red-300
                         disabled:opacity-50 disabled:cursor-not-allowed
                         touch-manipulation"
            >
              {isResending
                ? "Sending verification email..."
                : isResendCooldown
                  ? `Wait ${resendCooldownLabel}`
                  : "Resend verification email"}
            </button>
          )}
        </AlertBanner>
      ) : null}

      <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
        {formFields.map(({ name, placeholder, icon, type }) => (
          <FormInput
            key={name}
            icon={icon}
            type={type}
            name={name}
            placeholder={placeholder}
            value={form[name]}
            onChange={handleChange}
            onBlur={handleBlur}
            error={fieldErrors[name]?.message}
          />
        ))}

        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="flex items-center space-x-2 text-sm text-gray-700 dark:text-gray-300 min-h-11 cursor-pointer group select-none">
            <input
              type="checkbox"
              name="remember_me"
              checked={form.remember_me}
              onChange={handleChange}
              className="form-checkbox text-primary rounded border-gray-300 dark:border-gray-600 dark:bg-[#121212] focus:ring-primary/50 cursor-pointer"
            />
            <span className="group-hover:text-gray-900 dark:group-hover:text-white transition-colors">
              Remember me
            </span>
          </label>

          <Link
            to="/forgot-password"
            className="text-sm text-primary font-semibold hover:underline min-h-11 flex items-center px-1"
          >
            Forgot Password?
          </Link>
        </div>

        <SocialLogin rememberMe={form.remember_me} />

        <button
          type="submit"
          disabled={isPending || isRateLimited}
          className="w-full bg-primary text-white py-3 rounded-lg font-bold
                     hover:opacity-90 transition-opacity
                     disabled:opacity-60 disabled:cursor-not-allowed
                     shadow-lg shadow-primary/25 touch-manipulation"
        >
          {isPending
            ? "LOGGING IN..."
            : isRateLimited
              ? `Try again in ${retryCountdown}`
              : "LOGIN"}
        </button>
      </form>

      <p className="mt-8 text-center text-sm text-gray-600 dark:text-gray-400">
        Don't have an account?{" "}
        <Link
          to="/register"
          className="text-primary font-bold sm:ml-1 hover:underline min-h-11 items-center justify-center py-2 sm:py-0"
        >
          Create Account
        </Link>
      </p>
    </div>
  );
}