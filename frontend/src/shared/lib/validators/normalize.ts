// normalize.ts — the one place user input is cleaned before validation and
// submit. Mirrors the backend clean_email() (apps/accounts/validators.py):
// strip surrounding whitespace, lowercase. Validation and the request body
// both read the normalized value, so they can never disagree.

export const normalizeEmail = (email: string): string =>
  email.trim().toLowerCase();

// Form-level helper: returns the values with the email field normalized.
// Plugged into useAuthFormCore as `normalize`, so every form that has an
// email field gets the same cleaning before validate() and submit().
export const normalizeEmailField = <V extends { email: string }>(values: V): V => ({
  ...values,
  email: normalizeEmail(values.email),
});
