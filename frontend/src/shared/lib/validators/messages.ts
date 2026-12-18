// messages.ts — every validation message the frontend shows. Rules import
// from here; no rule returns a literal sentence.
// Where the text is the backend's, the comment names the source. Keep those
// identical. Client-only messages have no backend source.

import { PASSWORD_MIN_LENGTH } from "./passwordPolicy";

export const MSG = {
  // ── Shared: required (client-only) ───────────────────────────────────────
  requiredField: "This field is required.",

  // ── Email ────────────────────────────────────────────────────────────────
  // backend: apps/core/field_messages.py (INVALID_EMAIL)
  invalidEmail: "Enter a valid email address.",

  // ── Name ─────────────────────────────────────────────────────────────────
  // backend: apps/accounts/validators.py (validate_full_name)
  invalidFullName: "Please enter your full name (first and last name).",

  // ── Password ─────────────────────────────────────────────────────────────
  // backend: apps/core/field_messages.py (PASSWORD_MIN_LENGTH)
  passwordTooShort: `Password must be at least ${PASSWORD_MIN_LENGTH} characters.`,
  // Django NumericPasswordValidator
  passwordNumeric: "This password is entirely numeric.",
  // Django UserAttributeSimilarityValidator
  passwordTooSimilarToEmail: "The password is too similar to the email address.",
  // backend: apps/accounts/validators.py (validate_passwords_match)
  passwordsMismatch: "Passwords do not match.",

  // ── Phone ────────────────────────────────────────────────────────────────
  // backend: apps/accounts/validators.py (validate_pakistani_phone)
  invalidPakistaniPhone:
    "Enter a valid Pakistani phone number. Format: +923001234567 or 03001234567",

  // ── Image upload ─────────────────────────────────────────────────────────
  // backend: apps/accounts/validators.py (validate_image_file)
  imageTooLarge: "Image size must not exceed 2MB.",
  imageInvalidType: "Only JPEG, PNG and WebP images are allowed.",
} as const;