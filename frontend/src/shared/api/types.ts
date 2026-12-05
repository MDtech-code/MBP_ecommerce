// types.ts — TypeScript mirror of the backend response envelope.
// Source of truth: apps/core/api/exceptions.py (errors) and
// apps/core/api/mixins.py (success). Every endpoint speaks this shape.

import type { ErrorCodeValue, NonFieldCategoryValue } from "./error-codes";

// ─── Error side ──────────────────────────────────────────────────────────────

export interface ApiFieldError {
  message: string;
  code: string;
  // Backend lists extra messages here when DRF supplies more than one.
  details?: { message: string; code: string }[];
}

export interface ApiNonFieldError {
  category: NonFieldCategoryValue;
  message: string;
  code: string;
  extra: Record<string, unknown> | null;
}

export interface ApiErrors {
  code: ErrorCodeValue;
  fields: Record<string, ApiFieldError> | null;
  non_fields: ApiNonFieldError | null;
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
  errors: ApiErrors | null;
  meta: ApiMeta | null;
}

// ─── Frontend-normalized shapes (outputs of transformers.ts) ─────────────────

export interface ExtractedResponse<T = unknown> {
  data: T | null;
  message: string | null;
  meta: ApiMeta | null;
}

export interface NormalizedError {
  message: string;
  errors: ApiErrors | null;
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