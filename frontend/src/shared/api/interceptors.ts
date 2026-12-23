// interceptors.ts — axios auth pipeline: attaches the Bearer token to every
// request, transparently refreshes on 401 (single-flight with queued
// replays), and logs 429/5xx. Refresh token travels as an HttpOnly cookie.

import { api, authClient } from "./client";
import { REFRESH_TOKEN_PATH } from "./endpoints";
import { setAuthToken, getAuthToken, getCookie, COOKIE_NAMES,isLoggedOut  } from "@shared/lib";
import { ErrorCode } from "./error-codes";
import { useAuthStore } from "@entities/user";
import type { AxiosError } from "axios";

// Module augmentation: axios configs don't declare the retry flag; we attach
// it to a request the first time a 401 triggers a refresh. Merging it into
// axios's own interface makes it visible at every axios call site.
declare module "axios" {
  export interface InternalAxiosRequestConfig {
    _retry?: boolean;
  }
}

// Requests waiting for the in-flight refresh to finish.
interface PendingRequest {
  resolve: (token: string) => void;
  reject: (error: unknown) => void;
}

let isRefreshing: boolean = false;
let failedQueue: PendingRequest[] = [];

const processQueue = (error: unknown, token: string | null = null): void => {
  failedQueue.forEach((p) => {
    // Callers pass a token exactly when error is null — the union exists
    // only so one signature covers both outcomes.
    if (error) p.reject(error);
    else p.resolve(token as string);
  });
  failedQueue = [];
};

export const setupInterceptors = (): void => {
  console.log("[Interceptor] Setting up request and response interceptors...");

  // Request interceptor — attach token to every request
  api.interceptors.request.use(
    (config) => {
      const token = getAuthToken()
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      }
      return config
    },
    (error) => Promise.reject(error)
  )

  // Response interceptor — handle 401, 429
  api.interceptors.response.use(
    (response) => response,
    async (error: AxiosError) => {
      // axios always supplies config on call errors; `!` is compile-only,
      // runtime behavior unchanged.
      const originalRequest = error.config!
      const status = error.response?.status
      const wireErrors = (
        error.response?.data as {
          errors?: {
            code?: unknown;
            fields?: Record<string, { code?: unknown }> | null;
            non_fields?: { code?: unknown } | null;
            violations?: Array<{ code?: unknown }> | null;
          } | null;
        } | undefined
      )?.errors;
      const violations = Array.isArray(wireErrors?.violations)
        ? wireErrors.violations
        : [];
      const errorCodes = [
        wireErrors?.code,
        wireErrors?.non_fields?.code,
        ...Object.values(wireErrors?.fields ?? {}).map((fieldError) => fieldError?.code),
        ...violations.map((violation) => violation?.code),
      ];
      const isInvalidCredentials = errorCodes.includes(ErrorCode.INVALID_CREDENTIALS);
      if (error.code === "ECONNABORTED") {
        console.warn(
          "[Interceptor] Request timed out:",
          originalRequest?.url,
        );
      }
      if (isLoggedOut() ) {
        console.log("[Interceptor] Skipping 401 refresh — session is marked logged_out");
        return Promise.reject(error);
      }
      // ─── 401 handling ─────────────────────────────────────
      // Only refresh on token expiry — not invalid credentials
      if (
        status === 401 &&
        !originalRequest._retry &&
        !originalRequest.url?.includes(REFRESH_TOKEN_PATH) &&
        !isInvalidCredentials
      ) {
        if (isRefreshing) {
          console.log(
            "[Interceptor] Refresh already in progress — queueing request:",
            originalRequest?.url,
          );
          return new Promise<string>((resolve, reject) => {
            failedQueue.push({ resolve, reject });
          })
            .then((token) => {
              originalRequest.headers.Authorization = `Bearer ${token}`;
              return api(originalRequest);
            })
            .catch((err: unknown) => Promise.reject(err));
        }

        originalRequest._retry = true;
        isRefreshing = true;


        try {
          console.log(
            `[Interceptor] 401 detected — calling ${REFRESH_TOKEN_PATH} for:`,
            originalRequest?.url,
          );
          const response = await authClient.post(
            REFRESH_TOKEN_PATH,
            {},
            {
              withCredentials: true,
              headers: {
                "X-CSRFToken": getCookie(COOKIE_NAMES.CSRF_TOKEN),
              },
            },
          );

          // Refresh body envelope: { data: { access: string } }.
          const newToken: string = (response.data as { data: { access: string } }).data.access;
          console.log("[Interceptor] Token refresh succeeded — replaying queued requests");
          setAuthToken(newToken);
          processQueue(null, newToken);
          return api(originalRequest);
        } catch (err: unknown) {
          console.warn(
            "[Interceptor] Token refresh failed — logging out user",
            (err as { response?: { status?: number } })?.response?.status,
          );
          processQueue(err, null);
          useAuthStore.getState().logout();
          return Promise.reject(err);
        } finally {
          isRefreshing = false;
        }
      }

      // ─── 429 rate limit ───────────────────────────────────
      if (status === 429) {
        const retryAfter = error.response?.headers["retry-after"] || 60
        console.warn(`Rate limited. Retry after ${retryAfter}s`)
        // Could implement exponential backoff here later
        return Promise.reject(error)
      }

      // ─── 500 server error ─────────────────────────────────
      if (status !== undefined && status >= 500) {
        console.error("Server error:", error.response?.data)
      }

      return Promise.reject(error)
    }
  )
}