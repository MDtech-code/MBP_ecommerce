// shared/ui/auth/AlertBanner.tsx — inline status banner (Toast's static cousin).
// Variants: error / success / info. No timer, no fixed positioning: it flows
// in the page where placed and stays until unmount — use it when the PAGE
// wants a persistent message; use Toast for floating auto-dismiss news.

import type { ReactNode } from "react";

type AlertBannerType = "error" | "success" | "info";

interface AlertBannerVariant {
  role: "alert" | "status";
  className: string;
}

// Same keys, same shape as Toast's variantMap — the two siblings stay twins.
const variantMap: Record<AlertBannerType, AlertBannerVariant> = {
  error: {
    role: "alert",
    className:
      "text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800",
  },
  success: {
    role: "status",
    className:
      "text-green-700 dark:text-green-400 bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-800",
  },
  info: {
    role: "status",
    className:
      "text-blue-700 dark:text-blue-400 bg-blue-50 dark:bg-blue-900/20 border-blue-200 dark:border-blue-800",
  },
};

interface AlertBannerProps {
  type?: AlertBannerType;
  children: ReactNode;
  className?: string;
}

export default function AlertBanner({
  type = "error",
  children,
  className = "",
}: AlertBannerProps) {
  const variant = variantMap[type];

  return (
    <div
      role={variant.role}
      className={`text-sm border rounded-lg px-4 py-3 ${variant.className} ${className}`}
    >
      {children}
    </div>
  );
}