/**
 * src/shared/lib/cookies.ts
 * ─────────────────────────
 * Browser cookie read, write, and clear utilities.
 *
 * Architectural role:
 *   Single source of truth for reading and writing non-HttpOnly cookies via
 *   `document.cookie`. Contains zero network or domain business logic.
 *
 * Security & storage notes:
 *   - HttpOnly cookies (such as Django's `refresh_token`) cannot be accessed
 *     here; the browser attaches them automatically on credentialed requests.
 *   - Cookies are capped at ~4 KB and travel on every HTTP request. Use this
 *     module only for small client-server coordination tokens (`csrftoken`,
 *     `pending_verification_email`) or lightweight cross-subdomain flags—not
 *     large application state.
 */

export const COOKIE_NAMES = {
  CSRF_TOKEN: "csrftoken",
  PENDING_VERIFICATION_EMAIL: "pending_verification_email",
} as const;

export type KnownCookieName =
  (typeof COOKIE_NAMES)[keyof typeof COOKIE_NAMES];

export type CookieName = KnownCookieName | (string & {});

export type SameSitePolicy = "Strict" | "Lax" | "None";

export interface CookieOptions {
  maxAge?: number;
  expires?: Date;
  path?: string;
  domain?: string;
  secure?: boolean;
  sameSite?: SameSitePolicy;
}

export interface ClearCookieOptions {
  path?: string;
  domain?: string;
}

export const getCookie = (name: CookieName): string | null => {
  if (typeof document === "undefined" || !document.cookie) {
    return null;
  }

  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);

  // Use >= 2 so duplicate cookie names across sub-paths still resolve the latest match
  if (parts.length >= 2) {
    const raw = parts.pop()?.split(";").shift();
    if (!raw) return null;

    try {
      const decoded = decodeURIComponent(raw);
      if (import.meta.env.DEV) {
        console.debug(`[Cookies] Read "${name}":`, decoded);
      }
      return decoded;
    } catch (err: unknown) {
      console.warn(`[Cookies] Failed to decode cookie "${name}":`, err);
      return null;
    }
  }

  return null;
};

export const getJsonCookie = <T = unknown>(
  name: CookieName,
  fallback: T | null = null,
): T | null => {
  const rawString = getCookie(name);
  if (rawString === null) return fallback;

  try {
    return JSON.parse(rawString) as T;
  } catch (err: unknown) {
    console.warn(`[Cookies] Failed to parse JSON cookie "${name}":`, err);
    return fallback;
  }
};

export const setCookie = (
  name: CookieName,
  value: unknown,
  options: CookieOptions = {},
): void => {
  if (typeof document === "undefined") return;

  const {
    maxAge,
    expires,
    path = "/",
    domain,
    secure = window.location.protocol === "https:",
    sameSite = "Lax",
  } = options;

  // Browser spec requirement: SameSite=None cookies are rejected unless Secure is true
  const isSecure: boolean = sameSite === "None" ? true : secure;

  const serialized: string =
    typeof value === "string" ? value : JSON.stringify(value);
  const encoded: string = encodeURIComponent(serialized);

  let cookie = `${name}=${encoded}`;

  if (maxAge !== undefined) cookie += `; max-age=${maxAge}`;
  if (expires instanceof Date) cookie += `; expires=${expires.toUTCString()}`;
  if (path) cookie += `; path=${path}`;
  if (domain) cookie += `; domain=${domain}`;
  if (isSecure) cookie += `; secure`;
  if (sameSite) cookie += `; samesite=${sameSite}`;

  document.cookie = cookie;

  if (import.meta.env.DEV) {
    console.log(`[Cookies] Set "${name}" (path=${path}, sameSite=${sameSite})`);
  }
};

export const clearCookie = (
  name: CookieName,
  options: ClearCookieOptions = {},
): void => {
  if (typeof document === "undefined") return;

  const { path = "/", domain } = options;

  let cookie = `${name}=; Max-Age=0; path=${path}`;
  if (domain) cookie += `; domain=${domain}`;

  document.cookie = cookie;

  if (import.meta.env.DEV) {
    console.log(`[Cookies] Cleared "${name}" (path=${path})`);
  }
};