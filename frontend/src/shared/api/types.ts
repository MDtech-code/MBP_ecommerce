// types.ts — TypeScript mirror of the backend response envelope and the
// frontend-facing normalized error shape.

import type { ErrorCodeValue, NonFieldCategoryValue } from "./error-codes";

// ─── Error wire shapes ────────────────────────────────────────────────────────

export interface ApiFieldError {
  message: string;
  code: string;
  details?: { message: string; code: string }[];
}

export interface ApiNonFieldError {
  category: NonFieldCategoryValue;
  message: string;
  code: string;
  extra: Record<string, unknown> | null;
}

/** Legacy error object accepted during the backend transition. */
export interface ApiErrors {
  code: ErrorCodeValue;
  fields: Record<string, ApiFieldError> | null;
  non_fields: ApiNonFieldError | null;
}

export interface ApiViolation {
  source: { pointer: string } | null;
  code: string;
  message: string;
}

/** Problem-style error payload returned under the envelope's `errors` key. */
export interface ApiProblem {
  type: string;
  title: string;
  status: number;
  detail: string;
  instance?: string;
  code: string;
  violations: ApiViolation[];
  extra: Record<string, unknown> | null;
  [key: string]: unknown;
}

export type ApiErrorPayload = ApiErrors | ApiProblem;

// ─── Frontend-normalized error facade ────────────────────────────────────────

export interface NormalizedFieldError {
  message: string | null;
  code: string | null;
  details?: { message: string; code: string }[];
}

export interface NormalizedNonFieldError {
  category: NonFieldCategoryValue | null;
  message: string | null;
  code: string | null;
  extra: Record<string, unknown> | null;
  details?: { message: string; code: string }[];
}

/** Legacy-shaped facade produced by normalizeError for current feature hooks. */
export interface NormalizedApiErrors {
  code: string;
  fields: Record<string, NormalizedFieldError> | null;
  non_fields: NormalizedNonFieldError | null;
}

// ─── Meta side ───────────────────────────────────────────────────────────────

export interface ApiPagination {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  showing_from: number;
  showing_to: number;
  has_next: boolean;
  has_previous: boolean;
}

export interface ApiRateLimit {
  limit: number;
  remaining: number;
  resetAt: string;
}

export interface ApiMeta {
  request_id: string | null;
  pagination?: ApiPagination;
  rateLimit?: ApiRateLimit;
  // Backend may add extras (source, sort, elapsed_ms) per view.
  [key: string]: unknown;
}

// ─── The envelope ────────────────────────────────────────────────────────────

export interface ApiEnvelope<T = unknown> {
  success: boolean;
  message: string | null;
  data: T | null;
  errors: ApiErrorPayload | null;
  meta: ApiMeta | null;
}

// ─── Frontend-normalized response types (outputs of transformers.ts) ─────────

export interface ExtractedResponse<T = unknown> {
  data: T | null;
  message: string | null;
  meta: ApiMeta | null;
}

export interface NormalizedError {
  message: string;
  errors: NormalizedApiErrors | null;
  /** Original problem payload, retained for consumers needing its full details. */
  problem: ApiProblem | null;
  meta: ApiMeta | null;
  status: number | null;
  requestId: string | null;
  rateLimit: {
    limit: number | null;
    remaining: number;
    resetAt: string | null;
    retryAfterSeconds: number | null;
  } | null;

  isNetworkError: boolean;
  isServerError: boolean;
  isClientError: boolean;
  isAuthError: boolean;
  isForbidden: boolean;
  isNotFound: boolean;
  isConflict: boolean;
  isRateLimit: boolean;
}

export interface ExtractedErrors {
  fieldErrors: Record<string, { message: string | null; code: string | null }>;
  formError: string | null;
  formErrorCode: string | null;
  category: NonFieldCategoryValue | null;
  extra: Record<string, unknown> | null;
}
