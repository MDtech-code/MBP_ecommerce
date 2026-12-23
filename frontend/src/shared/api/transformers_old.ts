// transformers.ts — reads the backend response envelope into the shapes the
// frontend consumes. Success side: extractResponse / extractPagination /
// extractData / extractRateLimit. Error side: normalizeError / extractErrors.
// Envelope source of truth: apps/core/api/exceptions.py (errors) and
// apps/core/api/mixins.py (success); shapes live in ./types.ts.

import type {
  ApiEnvelope,
  ApiPagination,
  ApiRateLimit,
  ExtractedErrors,
  ExtractedResponse,
  NormalizedError,
} from "./types";
import type { AxiosResponse } from "axios";
import { ErrorCode, NonFieldCategory } from "./error-codes";

export { ErrorCode, NonFieldCategory };

// ─── Success side ────────────────────────────────────────────────────────────

// Unwraps an axios response into { data, message, meta } — passthrough only,
// no renaming or filtering. T is pinned by the caller when the service knows
// the payload type (e.g. extractResponse<Product[]>(response)).
export const extractResponse = <T>(
  axiosResponse: AxiosResponse,
): ExtractedResponse<T> => {
  // axios types .data as any — re-type it to the envelope on this one line
  // where the library's any enters our code. Everything below is typed.
  const envelope = axiosResponse.data as ApiEnvelope<T> | null;
  return {
    data: envelope?.data ?? null,
    message: envelope?.message ?? null,
    meta: envelope?.meta ?? null,
  };
};

// The only place that knows pagination lives at meta.pagination.
// Partial: {} (absent) is a valid result, so every field stays optional.
export const extractPagination = (
  result: ExtractedResponse | null | undefined,
): Partial<ApiPagination> => result?.meta?.pagination ?? {};

export const extractData = <T = unknown>(
  result: ExtractedResponse<T> | null | undefined,
  fallback: T | null = null,
): T | null => result?.data ?? fallback;

export const extractRateLimit = (
  result: ExtractedResponse | null | undefined,
): ApiRateLimit | null => result?.meta?.rateLimit ?? null;

// ─── Error side ──────────────────────────────────────────────────────────────

// Minimal duck-type of a thrown axios error. normalizeError accepts unknown
// (callers pass whatever React Query caught) and narrows by structure —
// identical to the original JS, which only ever checked .response.
interface RawErrorShape {
  response?: { status: number; data?: unknown };
}

// Normalizes a raw error into one consistent shape. Never throws.
// Guarantees are enforced by the NormalizedError return type: message is
// always a string; status / requestId / errors null when inapplicable;
// boolean flags for coarse branching, errors.code for fine-grained logic.
//
// non_fields.category may be "request" for DRF-native 4xx — treat category
// as display guidance; branch control flow on errors.code + status flags.
export const normalizeError = (rawAxiosError: unknown): NormalizedError => {
  const err = rawAxiosError as RawErrorShape | null | undefined;

  // Network failure — no response at all: timeout, DNS, CORS, server down.
  if (!err?.response) {
    return {
      message: "Network error. Please check your connection.",
      errors: null,
      meta: null,
      status: null,
      requestId: null,
      rateLimit: null,

      isNetworkError: true,
      isServerError: false,
      isClientError: false,
      isAuthError: false,
      isForbidden: false,
      isNotFound: false,
      isConflict: false,
      isRateLimit: false,
    };
  }

  const { status, data } = err.response;
  // Trust boundary: the error body is unverified wire data — assert the
  // envelope shape once here; everything below reads it as typed.
  const envelope = (data ?? null) as ApiEnvelope<unknown> | null;
  const isRateLimit = status === 429;

  return {
    message: envelope?.message ?? _deriveMessageFromStatus(status),

    errors: envelope?.errors ?? null,
    meta: envelope?.meta ?? null,
    status,
    requestId: envelope?.meta?.request_id ?? null,
    rateLimit: isRateLimit ? _deriveRateLimitInfo(envelope) : null,

    isNetworkError: false,
    isServerError: status >= 500,
    isClientError: status >= 400 && status < 500,
    isAuthError: status === 401,
    isForbidden: status === 403,
    isNotFound: status === 404,
    isConflict: status === 409,
    isRateLimit,
  };
};

// Splits a normalized error into field/form-level pieces for form UIs.
export const extractErrors = (
  normalized: NormalizedError | null | undefined,
): ExtractedErrors => {
  const rawFields = normalized?.errors?.fields ?? {};
  const nonField = normalized?.errors?.non_fields ?? null;

  const fieldErrors: ExtractedErrors["fieldErrors"] = {};
  for (const [field, detail] of Object.entries(rawFields)) {
    fieldErrors[field] = {
      message: detail?.message ?? null,
      code: detail?.code ?? null,
    };
  }

  return {
    fieldErrors,
    // Non-field message wins; otherwise a top-level message only when there
    // are no field errors to show (a field message would drown it out).
    formError:
      nonField?.message ??
      (Object.keys(rawFields).length === 0 ? normalized?.message ?? null : null),
    formErrorCode: nonField?.code ?? null,
    category: nonField?.category ?? null,
    extra: nonField?.extra ?? null,
  };
};

// ─── Private helpers ─────────────────────────────────────────────────────────

// Status→message fallback for malformed responses without a message field.
// Intentionally identical to backend _status_to_message() so UI text matches
// no matter which side produced it. 422 maps like 400 (DomainError's range).
const _deriveMessageFromStatus = (status: number): string => {
  const map: Record<number, string> = {
    400: "Invalid request data.",
    401: "Authentication required.",
    403: "You do not have permission to perform this action.",
    404: "The requested resource was not found.",
    405: "Method not allowed.",
    409: "This action conflicts with the current state of the resource.",
    422: "Invalid request data.",
    429: "Too many requests. Please slow down.",
    500: "An unexpected error occurred. Please try again later.",
    503: "The service is temporarily unavailable. Please try again shortly.",
  };
  return map[status] ?? "Request failed.";
};

// Complete 429 picture: prefers structured meta.rateLimit (server-computed,
// authoritative); falls back to parsing DRF's English throttle message only
// when meta.rateLimit is absent. The fallback is a safety net, not a second
// source of truth.
const _deriveRateLimitInfo = (
  envelope: ApiEnvelope<unknown> | null,
): NormalizedError["rateLimit"] => {
  const structured = envelope?.meta?.rateLimit ?? null;

  if (structured) {
    return {
      limit: structured.limit,
      remaining: structured.remaining,
      resetAt: structured.resetAt,
      retryAfterSeconds: Math.max(
        0,
        Math.round((new Date(structured.resetAt).getTime() - Date.now()) / 1000),
      ),
    };
  }

  const fallbackSeconds = _parseRetrySecondsFromMessage(
    envelope?.errors?.non_fields?.message,
  );
  return {
    limit: null,
    remaining: 0,
    resetAt:
      fallbackSeconds != null
        ? new Date(Date.now() + fallbackSeconds * 1000).toISOString()
        : null,
    retryAfterSeconds: fallbackSeconds,
  };
};

const _parseRetrySecondsFromMessage = (
  message: string | null | undefined,
): number | null => {
  if (!message) return null;
  const match = message.match(/available in (\d+) seconds?/i);
  return match ? parseInt(match[1], 10) : null;
};