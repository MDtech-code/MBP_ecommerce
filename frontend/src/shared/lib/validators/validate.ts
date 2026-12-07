// validate.ts — runs a schema against values; collects the first failure
// per field. Client errors carry code: null — same shape as server field
// errors, so both merge into one render path.

import type { Rule, FieldRules } from "./rules";

export interface ClientFieldError {
  message: string;
  code: null;
}

const runField = (rules: Rule[], value: string): string | null => {
  for (const rule of rules) {
    const error = rule(value);
    if (error !== null) return error;
  }
  return null;
};

export const run = (
  schema: FieldRules,
  values: Record<string, string>,
): Record<string, ClientFieldError> => {
  const errors: Record<string, ClientFieldError> = {};

  for (const [field, rules] of Object.entries(schema)) {
    const message = runField(rules, values[field]);
    if (message !== null) {
      errors[field] = { message, code: null };
    }
  }

  return errors;
};

export const hasErrors = (
  fieldErrors: Record<string, ClientFieldError>,
): boolean => Object.keys(fieldErrors).length > 0;