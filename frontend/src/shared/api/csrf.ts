
import { api } from "./client";

import { getCookie, COOKIE_NAMES } from "@shared/lib/cookies";

let csrfBootstrapPromise: Promise<void> | null = null;


export const ensureCsrfToken = (): Promise<void> => {
  if (getCookie(COOKIE_NAMES.CSRF_TOKEN)) {
    return Promise.resolve();
  }
  if (!csrfBootstrapPromise) {
    csrfBootstrapPromise = api
      .get("/api/csrf/", { withCredentials: true })
      .then(() => undefined) // resolved response unused — normalize to Promise<void>
      .catch((err: unknown) => {
        csrfBootstrapPromise = null;
        throw err;
      });
  }
  return csrfBootstrapPromise;
};