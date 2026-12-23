// transformers.js — shared adapter between backend wire envelopes and the
// frontend's existing response/error interfaces. Error parsing lives here so
// feature hooks do not need to understand backend JSON Pointers.

import { ErrorCode, NonFieldCategory } from "./error-codes";

/**
 * @typedef {import("./types").NormalizedError} NormalizedError
 * @typedef {import("./types").ExtractedErrors} ExtractedErrors
 * @typedef {import("./types").ExtractedResponse} ExtractedResponse
 * @typedef {import("./types").ApiPagination} ApiPagination
 * @typedef {import("./types").ApiRateLimit} ApiRateLimit
 */

export { ErrorCode, NonFieldCategory };

// ─── Success side ────────────────────────────────────────────────────────────

/**
 * Unwrap a successful Axios response while keeping the existing service shape.
 * @template T
 * @param {{ data?: unknown } | null | undefined} axiosResponse
 * @returns {ExtractedResponse<T>}
 */
export const extractResponse = (axiosResponse) => {
  const envelope = isRecord(axiosResponse?.data) ? axiosResponse.data : null;
  return {
    data: envelope?.data ?? null,
    message: typeof envelope?.message === "string" ? envelope.message : null,
    meta: isRecord(envelope?.meta) ? envelope.meta : null,
  };
};

/**
 * @param {ExtractedResponse | null | undefined} result
 * @returns {Partial<ApiPagination>}
 */
export const extractPagination = (result) => result?.meta?.pagination ?? {};

/**
 * @template T
 * @param {ExtractedResponse<T> | null | undefined} result
 * @param {T | null} [fallback]
 * @returns {T | null}
 */
export const extractData = (result, fallback = null) => result?.data ?? fallback;

/**
 * @param {ExtractedResponse | null | undefined} result
 * @returns {ApiRateLimit | null}
 */
export const extractRateLimit = (result) => result?.meta?.rateLimit ?? null;

// ─── Error side ──────────────────────────────────────────────────────────────

/**
 * @typedef {object} RawAxiosError
 * @property {{ status?: number, data?: unknown, headers?: unknown, [key: string]: unknown }=} response
 * @property {string=} code
 */

/**
 * Normalize either the previous {fields, non_fields} contract or the new
 * Problem Details-style object into a stable frontend-facing error shape.
 * The original problem object is retained on `problem`; `errors` is a
 * compatibility facade for existing feature hooks.
 *
 * @param {unknown} rawAxiosError
 * @returns {NormalizedError & { problem: Record<string, unknown> | null }}
 */
export const normalizeError = (rawAxiosError) => {
  const error = isRecord(rawAxiosError) ? /** @type {RawAxiosError} */ (rawAxiosError) : null;
  const response = isRecord(error?.response) ? error.response : null;

  // No HTTP response means a network-level failure (timeout, DNS, CORS, etc.).
  if (!response) {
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
      problem: null,
    };
  }

  const status = Number.isFinite(response.status) ? Number(response.status) : null;
  const envelope = isRecord(response.data) ? response.data : null;
  const wireErrors = envelope?.errors ?? null;
  const problem = isProblem(wireErrors) ? wireErrors : null;
  const errors = problem
    ? normalizeProblem(problem, envelope, status)
    : normalizeLegacyErrors(wireErrors, status);
  const meta = isRecord(envelope?.meta) ? envelope.meta : null;
  const message = firstString(
    envelope?.message,
    problem?.detail,
    status == null ? null : deriveMessageFromStatus(status),
  ) ?? "Request failed.";
  const isRateLimit = status === 429;

  return {
    message,
    errors,
    meta,
    status,
    requestId: typeof meta?.request_id === "string" ? meta.request_id : null,
    rateLimit: isRateLimit
      ? deriveRateLimitInfo(envelope, problem, errors, response.headers)
      : null,
    isNetworkError: false,
    isServerError: status != null && status >= 500,
    isClientError: status != null && status >= 400 && status < 500,
    isAuthError: status === 401,
    isForbidden: status === 403,
    isNotFound: status === 404,
    isConflict: status === 409,
    isRateLimit,
    problem,
  };
};

/**
 * Extract the current form-facing fields from the normalized compatibility
 * shape. Field controls keep their existing first-message behavior; every
 * message remains available under each field's `details` property and under
 * `normalized.problem.violations` for consumers that need the full list.
 *
 * @param {NormalizedError | null | undefined} normalized
 * @returns {ExtractedErrors}
 */
export const extractErrors = (normalized) => {
  const rawFields = isRecord(normalized?.errors?.fields)
    ? normalized.errors.fields
    : {};
  const nonField = isRecord(normalized?.errors?.non_fields)
    ? normalized.errors.non_fields
    : null;

  const fieldErrors = Object.create(null);
  for (const [field, detail] of Object.entries(rawFields)) {
    fieldErrors[field] = {
      message: typeof detail?.message === "string" ? detail.message : null,
      code: typeof detail?.code === "string" ? detail.code : null,
    };
  }

  return {
    fieldErrors,
    formError:
      (typeof nonField?.message === "string" ? nonField.message : null) ??
      (Object.keys(rawFields).length === 0 ? normalized?.message ?? null : null),
    formErrorCode: typeof nonField?.code === "string" ? nonField.code : null,
    category: typeof nonField?.category === "string" ? nonField.category : null,
    extra: isRecord(nonField?.extra) ? nonField.extra : null,
  };
};

// ─── Wire-shape conversion ───────────────────────────────────────────────────

/** @param {unknown} value */
function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

/** @param {unknown} value */
function isProblem(value) {
  return (
    isRecord(value) &&
    Array.isArray(value.violations) &&
    typeof value.code === "string"
  );
}

/** @param {unknown} value */
function isLegacyErrors(value) {
  return isRecord(value) && ("fields" in value || "non_fields" in value || "code" in value);
}

/**
 * Keep a sanitized legacy-shaped facade for existing feature code. Invalid or
 * absent error objects become null rather than being trusted as typed data.
 * @param {unknown} value
 * @param {number | null} status
 */
function normalizeLegacyErrors(value, status) {
  if (!isLegacyErrors(value)) return null;
  return {
    code: typeof value.code === "string" ? value.code : deriveErrorCodeFromStatus(status),
    fields: isRecord(value.fields) ? value.fields : null,
    non_fields: isRecord(value.non_fields) ? value.non_fields : null,
  };
}

/**
 * Convert JSON Pointer tokens back to a stable form key. Flat names (the common
 * case) are unchanged; nested paths use dot-separated tokens while the exact
 * pointer remains available in `problem`.
 * @param {unknown} pointer
 * @returns {string[] | null}
 */
function parseJsonPointer(pointer) {
  if (typeof pointer !== "string" || !pointer.startsWith("/")) return null;
  return pointer
    .slice(1)
    .split("/")
    .map((token) => token.replace(/~1/g, "/").replace(/~0/g, "~"));
}

/** @param {string[]} tokens */
function fieldKeyFromPointer(tokens) {
  return tokens.length === 1 ? tokens[0] : tokens.join(".");
}

/**
 * @param {Record<string, unknown>} problem
 * @param {Record<string, unknown> | null} envelope
 * @param {number | null} status
 */
function normalizeProblem(problem, envelope, status) {
  const fieldGroups = new Map();
  const generalViolations = [];
  const violations = Array.isArray(problem.violations) ? problem.violations : [];

  for (const rawViolation of violations) {
    if (!isRecord(rawViolation)) continue;
    const violation = {
      message: typeof rawViolation.message === "string" ? rawViolation.message : "Request failed.",
      code: typeof rawViolation.code === "string" ? rawViolation.code : "invalid",
    };
    const pointer = isRecord(rawViolation.source) ? rawViolation.source.pointer : null;
    const tokens = parseJsonPointer(pointer);

    if (!tokens?.length) {
      generalViolations.push(violation);
      continue;
    }

    const field = fieldKeyFromPointer(tokens);
    const grouped = fieldGroups.get(field) ?? [];
    grouped.push(violation);
    fieldGroups.set(field, grouped);
  }

  const fields = Object.create(null);
  for (const [field, grouped] of fieldGroups) {
    const first = grouped[0];
    fields[field] = {
      message: first.message,
      code: first.code,
      ...(grouped.length > 1 ? { details: grouped } : {}),
    };
  }

  // The backend guarantees at least one violation. Retain a safe general
  // fallback for malformed/older problem payloads rather than returning an
  // empty error map to all current callers.
  if (fieldGroups.size === 0 && generalViolations.length === 0) {
    generalViolations.push({
      message: firstString(problem.detail, envelope?.message, status == null ? null : deriveMessageFromStatus(status)) ?? "Request failed.",
      code: "invalid",
    });
  }

  const familyCode = typeof problem.code === "string"
    ? problem.code
    : deriveErrorCodeFromStatus(status);
  const detail = firstString(problem.detail, envelope?.message, status == null ? null : deriveMessageFromStatus(status)) ?? "Request failed.";
  const publicExtra = isRecord(problem.extra) ? problem.extra : null;
  const hasGeneralViolation = generalViolations.length > 0;
  const nonField = hasGeneralViolation || publicExtra
    ? {
        category: categoryFromFamily(familyCode, status),
        // Root `extra` still needs a legacy-access path, but must not invent a
        // form error when the problem contains only field violations.
        message: generalViolations[0]?.message ?? (fieldGroups.size === 0 ? detail : null),
        code: generalViolations[0]?.code ?? (fieldGroups.size === 0 ? familyCode : null),
        extra: publicExtra,
        ...(generalViolations.length > 1 ? { details: generalViolations } : {}),
      }
    : null;

  return {
    code: familyCode,
    fields: fieldGroups.size > 0 ? fields : null,
    non_fields: nonField,
  };
}

// ─── Private helpers ─────────────────────────────────────────────────────────

/** @param {...unknown} values */
function firstString(...values) {
  return values.find((value) => typeof value === "string" && value.length > 0) ?? null;
}

/** @param {number | null} status */
function deriveErrorCodeFromStatus(status) {
  const map = {
    400: ErrorCode.BAD_REQUEST,
    401: ErrorCode.AUTHENTICATION_ERROR,
    403: ErrorCode.PERMISSION_ERROR,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
    406: ErrorCode.NOT_ACCEPTABLE,
    409: ErrorCode.CONFLICT_ERROR,
    415: ErrorCode.UNSUPPORTED_MEDIA_TYPE,
    422: ErrorCode.UNPROCESSABLE_ENTITY_ERROR,
    429: ErrorCode.RATE_LIMIT_EXCEEDED,
    500: ErrorCode.SERVER_ERROR,
    502: ErrorCode.SERVER_ERROR,
    503: ErrorCode.SERVER_ERROR,
    504: ErrorCode.SERVER_ERROR,
  };
  return (status != null && map[status]) || ErrorCode.SERVER_ERROR;
}

/** @param {number} status */
function deriveMessageFromStatus(status) {
  const map = {
    400: "Invalid request data.",
    401: "Authentication required.",
    403: "You do not have permission to perform this action.",
    404: "The requested resource was not found.",
    405: "Method not allowed.",
    406: "The requested response format is not acceptable.",
    409: "This action conflicts with the current state of the resource.",
    415: "Unsupported media type.",
    422: "Invalid request data.",
    429: "Too many requests. Please slow down.",
    500: "An unexpected error occurred. Please try again later.",
    502: "The upstream service returned an invalid response.",
    503: "The service is temporarily unavailable. Please try again shortly.",
    504: "The upstream service timed out. Please try again shortly.",
  };
  return map[status] ?? "Request failed.";
}

/**
 * @param {string} familyCode
 * @param {number | null} status
 */
function categoryFromFamily(familyCode, status) {
  if (familyCode === ErrorCode.VALIDATION_ERROR) return NonFieldCategory.VALIDATION;
  if (
    (status != null && status >= 500) ||
    familyCode === ErrorCode.SERVER_ERROR ||
    familyCode === "infrastructure_error" ||
    familyCode === "internal_server_error"
  ) {
    return NonFieldCategory.SYSTEM;
  }
  if (
    familyCode === ErrorCode.DOMAIN_ERROR ||
    familyCode === ErrorCode.CONFLICT_ERROR ||
    familyCode === ErrorCode.UNPROCESSABLE_ENTITY_ERROR
  ) {
    return NonFieldCategory.DOMAIN;
  }
  return NonFieldCategory.REQUEST;
}

/** @param {unknown} headers */
function readRetryAfter(headers) {
  if (typeof headers?.get === "function") {
    const value = headers.get("retry-after");
    if (value != null) return value;
  }
  if (!isRecord(headers)) return null;
  return headers["retry-after"] ?? headers["Retry-After"] ?? null;
}

/** @param {unknown} value */
function parseRetryAfterSeconds(value) {
  if (typeof value === "number" && Number.isFinite(value)) {
    return Math.max(0, Math.round(value));
  }
  if (typeof value !== "string" || !value.trim()) return null;

  const seconds = Number(value);
  if (Number.isFinite(seconds)) return Math.max(0, Math.round(seconds));

  const retryAt = Date.parse(value);
  if (!Number.isFinite(retryAt)) return null;
  return Math.max(0, Math.round((retryAt - Date.now()) / 1000));
}

/** @param {string | null | undefined} message */
function parseRetrySecondsFromMessage(message) {
  if (typeof message !== "string" || !message) return null;
  const match = message.match(/available in (\d+) seconds?/i);
  return match ? Number.parseInt(match[1], 10) : null;
}

/** @param {unknown} value */
function isFiniteNumber(value) {
  return typeof value === "number" && Number.isFinite(value);
}

/**
 * Structured metadata is authoritative. The header and message parsers are
 * fallbacks for older/custom 429 responses where rateLimit metadata is absent.
 *
 * @param {Record<string, unknown> | null} envelope
 * @param {Record<string, unknown> | null} problem
 * @param {unknown} normalizedErrors
 * @param {unknown} headers
 */
function deriveRateLimitInfo(envelope, problem, normalizedErrors, headers) {
  const meta = isRecord(envelope?.meta) ? envelope.meta : null;
  const structured = isRecord(meta?.rateLimit) ? meta.rateLimit : null;

  if (structured) {
    const resetAt = typeof structured.resetAt === "string" ? structured.resetAt : null;
    const resetTimestamp = resetAt ? Date.parse(resetAt) : Number.NaN;
    return {
      limit: isFiniteNumber(structured.limit) ? structured.limit : null,
      remaining: isFiniteNumber(structured.remaining) ? structured.remaining : 0,
      resetAt,
      retryAfterSeconds: Number.isFinite(resetTimestamp)
        ? Math.max(0, Math.round((resetTimestamp - Date.now()) / 1000))
        : null,
    };
  }

  const headerSeconds = parseRetryAfterSeconds(readRetryAfter(headers));
  const nonFieldMessage = isRecord(normalizedErrors) && isRecord(normalizedErrors.non_fields)
    ? normalizedErrors.non_fields.message
    : null;
  const generalViolation = Array.isArray(problem?.violations)
    ? problem.violations.find((item) => isRecord(item) && item.source == null)
    : null;
  const candidates = [
    nonFieldMessage,
    generalViolation?.message,
    problem?.detail,
    envelope?.message,
  ];
  const messageSeconds = candidates
    .map(parseRetrySecondsFromMessage)
    .find((seconds) => seconds != null) ?? null;
  const retryAfterSeconds = headerSeconds ?? messageSeconds;

  return {
    limit: null,
    remaining: 0,
    resetAt: retryAfterSeconds == null
      ? null
      : new Date(Date.now() + retryAfterSeconds * 1000).toISOString(),
    retryAfterSeconds,
  };
}
