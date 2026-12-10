// src/pages/auth/reset-password/ui/ResetPasswordPage.tsx

import { Link } from "react-router-dom";
import { Lock } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { FormInput, Toast } from "@shared/ui";
import { AuthIconBadge, AuthPageHeader } from "@widgets/auth";
import { useResetPasswordForm } from "@features/auth";
import type { ResetFormValues } from "@features/auth";

interface ResetField {
  
  name: keyof ResetFormValues;
  placeholder: string;
  icon: LucideIcon;
  type: string;
}

export default function ResetPasswordPage() {
  const {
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
  } = useResetPasswordForm();

  // Token missing from URL — error state, no form, no API call.
  if (tokenMissing) {
    return (
      <div className="text-center">
        <AuthPageHeader title="Reset Password" />

        <div className="mt-6">
          <AuthIconBadge icon={Lock} badge="✕" />
        </div>

        {formError && <Toast type="error">{formError}</Toast>}

        <div className="mt-6">
          <Link
            to="/forgot-password"
            className="block w-full bg-primary text-white py-3 rounded-lg
                       font-bold text-center hover:opacity-90 transition-opacity
                       shadow-lg shadow-primary/25 touch-manipulation"
          >
            REQUEST NEW LINK
          </Link>
        </div>
      </div>
    );
  }

  const formFields: ResetField[] = [
    {
      name: "password",
      placeholder: "Enter new password",
      icon: Lock,
      type: "password",
    },
    {
      name: "confirm_password",
      placeholder: "Confirm new password",
      icon: Lock,
      type: "password",
    },
  ];

  return (
    <div>
      {/* Same widget as the tokenMissing branch — one source of truth */}
      <AuthPageHeader title="Reset Password" />

      <div className="mt-6">
        <AuthIconBadge icon={Lock} badge="↻" />
      </div>

      <p className="mt-4 text-center text-sm text-gray-600 dark:text-gray-300">
        Create a new password for your account.
      </p>

      {/* non-field error (invalid/expired token, rate limit) */}
      {formError && <Toast type="error">{formError}</Toast>}

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        {formFields.map(({ name, placeholder, icon, type }) => (
          <FormInput
            key={name}
            icon={icon}
            type={type}
            name={name}
            placeholder={placeholder}
            value={fields[name]}
            onChange={handleChange}
            onBlur={handleBlur}
            error={fieldErrors[name]?.message ?? null}
          />
        ))}

        <button
          type="submit"
          disabled={isPending || isRateLimited}
          className="w-full bg-primary text-white py-3 rounded-lg font-bold
                     hover:opacity-90 transition-opacity
                     disabled:opacity-60 disabled:cursor-not-allowed
                     shadow-lg shadow-primary/25 touch-manipulation"
        >
          {isPending
            ? "RESETTING..."
            : isRateLimited
              ? `Try again in ${retryCountdown}`
              : "RESET PASSWORD"}
        </button>
      </form>
    </div>
  );
}
