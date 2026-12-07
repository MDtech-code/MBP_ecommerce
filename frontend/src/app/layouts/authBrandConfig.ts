// authBrandConfig.ts — path → brand text for each auth page.
// Keys must match the router paths exactly (trailing slashes are
// normalized away in AuthLayout before lookup).

import type { AuthBrandContent } from "@widgets/auth";

export const AUTH_BRAND_CONFIG: Record<string, AuthBrandContent> = {
  "/login": {
    title: "WELCOME BACK",
    highlight: "RIDER!",
    description: "Login to your account and continue your journey.",
  },
  "/register": {
    title: "JOIN THE",
    highlight: "BIKEXPRESS FAMILY!",
    description: "Create your account and get access to exclusive offers.",
  },
  "/forgot-password": {
    title: "FORGOT YOUR",
    highlight: "PASSWORD?",
    description: "Enter your email and we will send you a reset link.",
  },
  "/forgot-password/sent": {
    title: "CHECK YOUR",
    highlight: "EMAIL!",
    description: "We have sent a password reset link. Check your inbox.",
  },
  "/reset-password": {
    title: "RESET YOUR",
    highlight: "PASSWORD!",
    description: "Create a strong new password to keep your account secure.",
  },
  "/verify-email": {
    title: "CHECK YOUR",
    highlight: "INBOX!",
    description: "One step away from joining the BikeExpress family.",
  },
};