// schemas.ts — which rules apply to which field. registerSchema is a
// function because confirm_password's rule needs the current password.

import {
  required,
  emailFormat,
  fullName,
  strongPassword,
  notSimilarToEmail,
  matchesField,
  pakistaniPhone,
} from "./rules";
import type {  FieldRules } from "./rules";

export const registerSchema = (form: {email:string; password: string }): FieldRules => ({
  full_name: [required, fullName],
  email: [required, emailFormat],
  password: [required, strongPassword, notSimilarToEmail(form.email)],
  confirm_password: [required, matchesField(form.password)],
});

export const loginSchema: FieldRules = {
  email: [required, emailFormat],
  password: [required],
};


export const forgotPasswordSchema: FieldRules = {
  email: [required, emailFormat],
};


export const resetPasswordSchema = (form: { password: string }): FieldRules => ({
  password: [required, strongPassword],
  confirm_password: [required, matchesField(form.password)],
});

export const phoneSchema: FieldRules = {
  phone: [required, pakistaniPhone],
};

