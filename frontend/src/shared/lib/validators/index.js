// shared/lib/validators/index.js



export { run, hasErrors } from "./validate";
export { normalizeEmail, normalizeEmailField } from "./normalize";
export { registerSchema, loginSchema,forgotPasswordSchema,resetPasswordSchema, phoneSchema } from "./schemas";


export {
  required,
  emailFormat,
  fullName,
  strongPassword,
  matchesField,
  pakistaniPhone,
  imageMaxSize,
  imageAllowedType,
} from "./rules";