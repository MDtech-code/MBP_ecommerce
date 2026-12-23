// transformers.ts — adapter between backend wire envelopes and the frontend's
// existing response/error interfaces. Feature hooks do not parse JSON Pointers.

import { ErrorCode, NonFieldCategory } from "./error-codes";
import type {
  ApiMeta,
  ApiPagination,
  ApiProblem,
  ApiRateLimit,
  ExtractedErrors,
  ExtractedResponse,
  NormalizedApiErrors,
  NormalizedError,
  NormalizedFieldError,
  NormalizedNonFieldError,
} from "./types";

export { ErrorCode, NonFieldCategory };

interface AxiosErrorLike {
  response?: {
    status?: unknown;
    data?: unknown;
    headers?: unknown;
  };
}

type ProblemCandidate = Record<string, unknown> & {
  code: string;
  violations: unknown[];
};

interface ViolationDetail {
  message: string;
  code: string;
}

// ─── Success side ────────────────────────────────────────────────────────────

/** Unwrap a successful Axios response while keeping the existing service shape. */
export const extractResponse = <T = unknown>(
  axiosResponse: { data?: unknown } | null | undefined,
): ExtractedResponse<T> => {
  const envelope = isRecord(axiosResponse?.data) ? axiosResponse.data : null;
  return {
    data: (envelope?.data as T | null | undefined) ?? null,
    message: typeof envelope?.message === "string" ? envelope.message : null,
    meta: isRecord(envelope?.meta) ? (envelope.meta as unknown as ApiMeta) : null,
  };
};

/** The only place that knows pagination lives at meta.pagination. */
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

/**
 * Normalize either the previous {fields, non_fields} contract or the new
 * Problem Details-style object into a stable frontend-facing error shape.
 * The original problem object is retained on `problem`; `errors` is the
 * compatibility facade for existing feature hooks.
 */
export const normalizeError = (rawAxiosError: unknown): NormalizedError => {
  const error = isRecord(rawAxiosError)
    ? (rawAxiosError as AxiosErrorLike)
    : null;
  const response = error?.response;

  // No HTTP response means a network-level failure (timeout, DNS, CORS, etc.).
  if (!isRecord(response)) {
    return {
      message: "Network error. Please check your connection.",
      errors: null,
      problem: null,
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

  const status =
    typeof response.status === "number" && Number.isFinite(response.status)
      ? response.status
      : null;
  const envelope = isRecord(response.data) ? response.data : null;
  const wireErrors = envelope?.errors ?? null;
  const problem = isProblem(wireErrors) ? wireErrors : null;
  const errors = problem
    ? normalizeProblem(problem, envelope, status)
    : normalizeLegacyErrors(wireErrors, status);
  const meta = isRecord(envelope?.meta)
    ? (envelope.meta as unknown as ApiMeta)
    : null;
  const message =
    firstString(
      envelope?.message,
      problem?.detail,
      status == null ? null : deriveMessageFromStatus(status),
    ) ?? "Request failed.";
  const isRateLimit = status === 429;

  return {
    message,
    errors,
    problem: problem ? (problem as unknown as ApiProblem) : null,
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
  };
};

/**
 * Extract the existing form-facing values. Controls keep their first-message
 * behavior; additional violations remain available under `details` and the
 * original `problem.violations` array.
 */
export const extractErrors = (
  normalized: NormalizedError | null | undefined,
): ExtractedErrors => {
  const rawFields = normalized?.errors?.fields ?? {};
  const nonField = normalized?.errors?.non_fields ?? null;
  const fieldErrors = Object.create(null) as ExtractedErrors["fieldErrors"];

  for (const [field, detail] of Object.entries(rawFields)) {
    fieldErrors[field] = {
      message: detail.message,
      code: detail.code,
    };
  }

  return {
    fieldErrors,
    formError:
      nonField?.message ??
      (Object.keys(rawFields).length === 0 ? normalized?.message ?? null : null),
    formErrorCode: nonField?.code ?? null,
    category: nonField?.category ?? null,
    extra: nonField?.extra ?? null,
  };
};

// ─── Wire-shape conversion ───────────────────────────────────────────────────

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function isProblem(value: unknown): value is ProblemCandidate {
  return (
    isRecord(value) &&
    Array.isArray(value.violations) &&
    typeof value.code === "string"
  );
}

function isLegacyErrors(value: unknown): value is Record<string, unknown> {
  return (
    isRecord(value) &&
    ("fields" in value || "non_fields" in value || "code" in value)
  );
}

function normalizeLegacyErrors(
  value: unknown,
  status: number | null,
): NormalizedApiErrors | null {
  if (!isLegacyErrors(value)) return null;

  return {
    code:
      typeof value.code === "string"
        ? value.code
        : deriveErrorCodeFromStatus(status),
    fields: normalizeLegacyFields(value.fields),
    non_fields: normalizeLegacyNonField(value.non_fields),
  };
}

function normalizeLegacyFields(
  value: unknown,
): Record<string, NormalizedFieldError> | null {
  if (!isRecord(value)) return null;

  const fields = Object.create(null) as Record<string, NormalizedFieldError>;
  for (const [field, detail] of Object.entries(value)) {
    if (!isRecord(detail)) continue;

    const normalized: NormalizedFieldError = {
      message: typeof detail.message === "string" ? detail.message : null,
      code: typeof detail.code === "string" ? detail.code : null,
    };
    const details = normalizeViolationDetails(detail.details);
    if (details) normalized.details = details;
    fields[field] = normalized;
  }
  return fields;
}

function normalizeLegacyNonField(
  value: unknown,
): NormalizedNonFieldError | null {
  if (!isRecord(value)) return null;

  const normalized: NormalizedNonFieldError = {
    category: isNonFieldCategory(value.category) ? value.category : null,
    message: typeof value.message === "string" ? value.message : null,
    code: typeof value.code === "string" ? value.code : null,
    extra: isRecord(value.extra) ? value.extra : null,
  };
  const details = normalizeViolationDetails(value.details);
  if (details) normalized.details = details;
  return normalized;
}

function normalizeViolationDetails(value: unknown): ViolationDetail[] | undefined {
  if (!Array.isArray(value)) return undefined;
  return value
    .filter(isRecord)
    .map((detail) => ({
      message:
        typeof detail.message === "string" ? detail.message : "Request failed.",
      code: typeof detail.code === "string" ? detail.code : "invalid",
    }));
}

function isNonFieldCategory(
  value: unknown,
): value is NonNullable<NormalizedNonFieldError["category"]> {
  const categories: string[] = Object.values(NonFieldCategory);
  return typeof value === "string" && categories.includes(value);
}

/**
 * Convert JSON Pointer tokens to a stable frontend form key. Flat names are
 * unchanged; nested paths use dot-separated tokens while the original pointer
 * remains available on `problem`.
 */
function parseJsonPointer(pointer: unknown): string[] | null {
  if (typeof pointer !== "string" || !pointer.startsWith("/")) return null;
  return pointer
    .slice(1)
    .split("/")
    .map((token) => token.replace(/~1/g, "/").replace(/~0/g, "~"));
}

function fieldKeyFromPointer(tokens: string[]): string {
  return tokens.length === 1 ? tokens[0] : tokens.join(".");
}

function normalizeProblem(
  problem: ProblemCandidate,
  envelope: Record<string, unknown> | null,
  status: number | null,
): NormalizedApiErrors {
  const fieldGroups = new Map<string, ViolationDetail[]>();
  const generalViolations: ViolationDetail[] = [];

  for (const rawViolation of problem.violations) {
    if (!isRecord(rawViolation)) continue;
    const violation: ViolationDetail = {
      message:
        typeof rawViolation.message === "string"
          ? rawViolation.message
          : "Request failed.",
      code:
        typeof rawViolation.code === "string" ? rawViolation.code : "invalid",
    };
    const pointer = isRecord(rawViolation.source)
      ? rawViolation.source.pointer
      : null;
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

  const fields = Object.create(null) as Record<string, NormalizedFieldError>;
  for (const [field, grouped] of fieldGroups) {
    const first = grouped[0];
    fields[field] = {
      message: first.message,
      code: first.code,
      ...(grouped.length > 1 ? { details: grouped } : {}),
    };
  }

  // A valid backend problem always has at least one violation. Keep a safe
  // fallback for malformed payloads rather than returning empty error maps.
  if (fieldGroups.size === 0 && generalViolations.length === 0) {
    generalViolations.push({
      message:
        firstString(
          problem.detail,
          envelope?.message,
          status == null ? null : deriveMessageFromStatus(status),
        ) ?? "Request failed.",
      code: "invalid",
    });
  }

  const familyCode = problem.code;
  const detail =
    firstString(
      problem.detail,
      envelope?.message,
      status == null ? null : deriveMessageFromStatus(status),
    ) ?? "Request failed.";
  const publicExtra = isRecord(problem.extra) ? problem.extra : null;
  const hasGeneralViolation = generalViolations.length > 0;
  const nonField: NormalizedNonFieldError | null =
    hasGeneralViolation || publicExtra
      ? {
          category: categoryFromFamily(familyCode, status),
          // Root `extra` needs a legacy access path but should not invent a
          // form-level error when this problem has only field violations.
          message:
            generalViolations[0]?.message ??
            (fieldGroups.size === 0 ? detail : null),
          code:
            generalViolations[0]?.code ??
            (fieldGroups.size === 0 ? familyCode : null),
          extra: publicExtra,
          ...(generalViolations.length > 1
            ? { details: generalViolations }
            : {}),
        }
      : null;

  return {
    code: familyCode,
    fields: fieldGroups.size > 0 ? fields : null,
    non_fields: nonField,
  };
}

// ─── Private helpers ─────────────────────────────────────────────────────────

function firstString(...values: unknown[]): string | null {
  for (const value of values) {
    if (typeof value === "string" && value.length > 0) return value;
  }
  return null;
}

function deriveErrorCodeFromStatus(status: number | null): string {
  const map: Record<number, string> = {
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

function deriveMessageFromStatus(status: number): string {
  const map: Record<number, string> = {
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

function categoryFromFamily(
  familyCode: string,
  status: number | null,
): NormalizedNonFieldError["category"] {
  if (familyCode === ErrorCode.VALIDATION_ERROR) {
    return NonFieldCategory.VALIDATION;
  }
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

function readRetryAfter(headers: unknown): unknown {
  if (isRecord(headers) && typeof headers.get === "function") {
    const getHeader = headers.get as (name: string) => unknown;
    const value = getHeader.call(headers, "retry-after");
    if (value != null) return value;
  }
  if (!isRecord(headers)) return null;
  return headers["retry-after"] ?? headers["Retry-After"] ?? null;
}

function parseRetryAfterSeconds(value: unknown): number | null {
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

function parseRetrySecondsFromMessage(message: unknown): number | null {
  if (typeof message !== "string" || !message) return null;
  const match = message.match(/available in (\d+) seconds?/i);
  return match ? Number.parseInt(match[1], 10) : null;
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** Structured metadata is authoritative; header/message parsing is a fallback. */
function deriveRateLimitInfo(
  envelope: Record<string, unknown> | null,
  problem: ProblemCandidate | null,
  normalizedErrors: NormalizedApiErrors | null,
  headers: unknown,
): NonNullable<NormalizedError["rateLimit"]> {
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
  const generalViolation = problem?.violations.find(
    (item) => isRecord(item) && item.source == null,
  );
  const generalMessage = isRecord(generalViolation)
    ? generalViolation.message
    : null;
  const candidates: unknown[] = [
    normalizedErrors?.non_fields?.message,
    generalMessage,
    problem?.detail,
    envelope?.message,
  ];
  let messageSeconds: number | null = null;
  for (const candidate of candidates) {
    messageSeconds = parseRetrySecondsFromMessage(candidate);
    if (messageSeconds != null) break;
  }
  const retryAfterSeconds = headerSeconds ?? messageSeconds;

  return {
    limit: null,
    remaining: 0,
    resetAt:
      retryAfterSeconds == null
        ? null
        : new Date(Date.now() + retryAfterSeconds * 1000).toISOString(),
    retryAfterSeconds,
  };
}
