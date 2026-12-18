// endpoints.ts — API paths the client calls outside the normal service layer
// (the 401 interceptor and the session bootstrap). One constant per path, so a
// route change is made here and nowhere else. Keep in step with the backend
// URL conf (apps/accounts/urls.py).

export const REFRESH_TOKEN_PATH = "/api/accounts/token/refresh/";
