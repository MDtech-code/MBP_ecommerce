// rules.ts — validation rules. One rule = one function: value in,
// error sentence or null out (null = pass). Messages come from messages.ts.
import { PASSWORD_MIN_LENGTH } from "./passwordPolicy";
import { MSG } from "./messages";
import { isTooSimilarToEmail } from "./passwordSimilarity";
import { normalizeEmail } from "./normalize";

export type Rule = (value: string) => string | null;

export type FieldRules = Record<string, Rule[]>;

export type FileRule = (file: File) => string | null;

export const required: Rule = (value) => {
  if (!value || !value.trim()) {
    return MSG.requiredField;
  }
  return null;
};

export const emailFormat: Rule = (value) => {
  if (!value) return null;
  const pattern = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
  if (!pattern.test(normalizeEmail(value))) {
    return MSG.invalidEmail;
  }
  return null;
};

export const fullName: Rule = (value) => {
  if (!value) return null;
  const normalized = value.trim().replace(/\s+/g, " ");
  if (normalized.split(" ").length < 2) {
    return MSG.invalidFullName;
  }
  return null;
};

export const strongPassword: Rule = (value) => {
  if (!value) return null;
  if (value.length < PASSWORD_MIN_LENGTH) {
    return MSG.passwordTooShort;
  }
  if (/^\d+$/.test(value)) {
    return MSG.passwordNumeric;
  }
  return null;
};

// Needs the email, so it is a factory like matchesField.
export const notSimilarToEmail =
  (email: string): Rule =>
  (value) => {
    if (!value) return null;
    return isTooSimilarToEmail(value, email) ? MSG.passwordTooSimilarToEmail : null;
  };

export const pakistaniPhone: Rule = (value) => {
  if (!value || !value.trim()) return null;
  const pattern = /^\+?92\d{10}$|^0\d{10}$/;
  if (!pattern.test(value.trim())) {
    return MSG.invalidPakistaniPhone;
  }
  return null;
};

// Closure: remembers otherValue from the moment the schema is built.
export const matchesField =
  (otherValue: string): Rule =>
  (value) => {
    if (!value) return null;
    if (value !== otherValue) {
      return MSG.passwordsMismatch;
    }
    return null;
  };

export const imageMaxSize: FileRule = (file) => {
  if (!file) return null;
  const maxBytes = 2 * 1024 * 1024;
  if (file.size > maxBytes) {
    return MSG.imageTooLarge;
  }
  return null;
};

export const imageAllowedType: FileRule = (file) => {
  if (!file) return null;
  const allowed = ["image/jpeg", "image/png", "image/webp"];
  if (!allowed.includes(file.type)) {
    return MSG.imageInvalidType;
  }
  return null;
};
// // rules.ts — validation rules. One rule = one function: value in,
// // error sentence or null out (null = pass).
// import { PASSWORD_MIN_LENGTH } from "./passwordPolicy";
// export type Rule = (value: string) => string | null;

// export type FieldRules = Record<string, Rule[]>;

// export type FileRule = (file: File) => string | null;

// export const required: Rule = (value) => {
//   if (!value || !value.trim()) {
//     return "This field is required.";
//   }
//   return null;
// };

// export const emailFormat: Rule = (value) => {
//   if (!value) return null;
//   const pattern = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
//   if (!pattern.test(value.trim())) {
//     return "Enter a valid email address.";
//   }
//   return null;
// };

// export const fullName: Rule = (value) => {
//   if (!value) return null;
//   const normalized = value.trim().replace(/\s+/g, " ");
//   if (normalized.split(" ").length < 2) {
//     return "Please enter your full name (first and last name).";
//   }
//   return null;
// };

// export const strongPassword: Rule = (value) => {
//   if (!value) return null;
//   if (value.length < PASSWORD_MIN_LENGTH) {
//     return `Password must be at least ${PASSWORD_MIN_LENGTH} characters long.`;
//   }
//   if (/^\d+$/.test(value)) {
//     return "Password cannot be entirely numeric.";
//   }
//   return null;
// };

// export const pakistaniPhone: Rule = (value) => {
//   if (!value || !value.trim()) return null;
//   const pattern = /^\+?92\d{10}$|^0\d{10}$/;
//   if (!pattern.test(value.trim())) {
//     return "Enter a valid Pakistani phone number. Format: +923001234567 or 03001234567";
//   }
//   return null;
// };

// // Closure: remembers otherValue from the moment the schema is built.
// export const matchesField =
//   (otherValue: string): Rule =>
//   (value) => {
//     if (!value) return null;
//     if (value !== otherValue) {
//       return "Passwords do not match.";
//     }
//     return null;
//   };

// export const imageMaxSize: FileRule = (file) => {
//   if (!file) return null;
//   const maxBytes = 2 * 1024 * 1024;
//   if (file.size > maxBytes) {
//     return "Image size must not exceed 2MB.";
//   }
//   return null;
// };

// export const imageAllowedType: FileRule = (file) => {
//   if (!file) return null;
//   const allowed = ["image/jpeg", "image/png", "image/webp"];
//   if (!allowed.includes(file.type)) {
//     return "Only JPEG, PNG and WebP images are allowed.";
//   }
//   return null;
// };