# Current Frontend Response and Error Handling

> **Purpose:** document the frontend's existing response/error adapter before the planned frontend refactor.
>
> **Important status:** this describes the frontend code that is still checked in; it does **not** describe the backend's current error payload. The backend refactor is already present on this branch (commit `6a452b9`), while the frontend still expects the previous `errors.fields` / `errors.non_fields` contract. Treat this as a pre-frontend-refactor snapshot and read the [frontend refactor plan](frontend_api_responce_error_refactor_plan.md) for the intended bridge.

## 1. The short version

The frontend has one shared Axios client and a shared transformer layer:

```text
Component / feature hook
        │
        ├─ successful request
        │      └─ service calls extractResponse()
        │             └─ component receives { data, message, meta }
        │
        └─ rejected HTTP request
               └─ React Query stores the Axios error
                      └─ normalizeError() reads status + response envelope
                             └─ extractErrors() or a feature hook reads fields/form error
```

The frontend's checked-in wire type still expects this legacy inner object:

```json
{
  "code": "validation_error",
  "fields": {
    "email": {
      "message": "Enter a valid email address.",
      "code": "email_invalid_format"
    }
  },
  "non_fields": null
}
```

A non-field application error used to look like:

```json
{
  "code": "conflict_error",
  "fields": null,
  "non_fields": {
    "category": "domain",
    "message": "An account with this email already exists.",
    "code": "email_already_exists",
    "extra": null
  }
}
```

The current backend instead puts a problem object with a `violations` array under `errors`. The existing frontend transformer does not yet convert that new object into its form-facing shape.

## 2. How requests and successful responses flow

### Axios clients

[`frontend/src/shared/api/client.ts`](../../frontend/src/shared/api/client.ts) creates two Axios instances:

- `api` is the normal client, using `API_BASE_URL` and `API_TIMEOUT`.
- `authClient` is the separate bootstrap/refresh client, with a shorter timeout and no auth interceptors. This avoids a refresh request recursively triggering the same 401-refresh path.

The API base URL is configured in `frontend/src/shared/config/api.ts`; when it is empty, the frontend uses relative URLs (for example through the Vite proxy).

[`interceptors.ts`](../../frontend/src/shared/api/interceptors.ts) attaches a stored bearer token to normal requests. On eligible 401 responses it attempts a single in-flight refresh and replays queued requests. It also logs rate-limit responses and server errors; for a 429 it reads the `Retry-After` response header.

### Successful responses

Service functions generally call `extractResponse()` after Axios resolves. The transformer returns only:

```ts
{ data, message, meta }
```

Pagination and rate-limit information are then read from `meta.pagination` and `meta.rateLimit`. The frontend does not need to understand the backend error schema on a successful request.

An error response is different: Axios rejects it, so it does not pass through the normal service success extraction path. React Query retains the rejection for a hook to normalize.

## 3. The legacy envelope expected by the frontend

The frontend's `ApiEnvelope<T>` in [`types.ts`](../../frontend/src/shared/api/types.ts) has the outer shape:

```ts
interface ApiEnvelope<T> {
  success: boolean;
  message: string | null;
  data: T | null;
  errors: ApiErrors | null;
  meta: ApiMeta | null;
}
```

For the legacy contract, `ApiErrors` is typed as:

```ts
interface ApiErrors {
  code: ErrorCodeValue;
  fields: Record<string, ApiFieldError> | null;
  non_fields: ApiNonFieldError | null;
}
```

The old backend error envelope therefore carried two different code levels:

- `errors.code` was the broad family (such as `validation_error`, `conflict_error`, or `server_error`).
- `errors.fields.<field>.code` or `errors.non_fields.code` was the more specific reason (such as `email_invalid_format`, `email_already_exists`, or `otp_expired`).

For a successful response, the outer `errors` value was normally `null`. For some old direct errors with no structured payload, it could also be `null` on an error response; the UI then relied on the outer `message`.

## 4. What the shared transformers do today

The central adapter is [`frontend/src/shared/api/transformers.ts`](../../frontend/src/shared/api/transformers.ts).

### `normalizeError(rawError)`

`normalizeError()` accepts an unknown value (usually a React Query/Axios error) and returns a stable `NormalizedError`:

- If there is no HTTP response, it returns a network-error message, null status/metadata, and `isNetworkError: true`.
- If there is an HTTP response, it reads the status and casts the body to the legacy `ApiEnvelope` type. It copies the envelope `message`, `errors`, and `meta`, and sets flags such as `isClientError`, `isAuthError`, `isConflict`, and `isRateLimit` from the HTTP status.
- The cast is a TypeScript assertion, not a runtime conversion or validation of the error shape.
- For 429 responses, structured `meta.rateLimit` is preferred. If it is absent, the old fallback parses the English `available in N seconds` text from `errors.non_fields.message`.

`NormalizedError` also contains `requestId`, `rateLimit`, and coarse status flags. The API query client uses those flags to decide whether queries should retry: client errors are not retried, network errors retry while `failureCount < 3`, and other errors retry while `failureCount < 2`. Mutations are not automatically retried.

### `extractErrors(normalized)`

`extractErrors()` is the legacy form adapter. It:

1. Copies each `errors.fields` entry's `message` and `code` into a `fieldErrors` map.
2. Uses `errors.non_fields.message` as `formError` when present.
3. Otherwise uses the outer normalized `message` as a form-level fallback only when there are no field errors.
4. Returns the non-field `code`, `category`, and `extra` separately.

A field can include a `details` array in the legacy wire type, but this extractor currently uses only the field's primary `message` and `code`; additional details are not surfaced through `fieldErrors`.

## 5. Where feature code consumes those results

The auth forms mostly use the shared contract rather than parsing Axios data themselves. [`useAuthFormCore.ts`](../../frontend/src/features/auth/model/useAuthFormCore.ts) calls `normalizeError()` and `extractErrors()`, merges server field errors over client-side validation errors, and exposes `fieldErrors`, `formError`, and `formErrorCode` to forms such as registration and login. Components generally display the first field message and form-level message they receive.

Other feature hooks still read the legacy `normalized.errors.fields` or `normalized.errors.non_fields` shape directly. The main current readers include:

- **Profile and address:** `useProfileForm.js`, `usePhoneVerification.js`, `AvatarModal.jsx`, and `useAddressForm.js`.
- **Security and authentication forms:** `useSecurityGate.js`, `useOTPEntryForm.js`, `useNewEmailOTPForm.js`, `useChangeEmailForm.js`, `useChangePasswordForm.js`, and `useDeleteAccountForm.js`.
- **Commerce/reviews:** `useCart.js`, `useOrderDetail.js`, `useCheckoutPayment.js`, `useProductReviews.js`, and `useMyReviews.js`.

These consumers use the old paths for several reasons: field messages, form messages, reason codes, and public extras such as `seconds_remaining` and `attempts_left`. That is why changing only a TypeScript interface would not make the frontend compatible with the new backend response.

`frontend/src/shared/api/error-codes.ts` is a separate frontend vocabulary intended to mirror backend error codes. UI decisions such as displaying the “email not verified” flow depend on specific reason codes, not just on the broad error family.

## 6. Current mismatch with the refactored backend

The backend now keeps the same outer envelope, but `errors` is a problem object with `type`, `title`, `status`, `detail`, `code`, `violations`, and `extra`. A field issue is represented by `violations[]` with a JSON Pointer such as `/email`; a general issue has `source: null`.

The existing `normalizeError()` copies `errors` through unchanged. It does not inspect `violations` or map JSON Pointers. As a result:

- The outer `message`, HTTP status, request ID, and available rate-limit metadata can still be read.
- The broad family at `errors.code` can still be read, but the specific cause has moved to `violations[].code`.
- Existing reads of `errors.fields` and `errors.non_fields` find no such properties on the new problem object. Field errors, general reason codes, and extras can therefore disappear from current form-specific handling.
- The 429 fallback parser still expects `errors.non_fields.message`; the refactored backend normally supplies structured `meta.rateLimit`, but the fallback also needs adapting.

**Deployment note:** the frontend in this snapshot is not yet a compatible consumer of the new backend error shape. Do not interpret this document as saying that the old frontend transformer can already parse the refactored problem object.

## 7. Source files to use as the current frontend reference

- API envelope and normalized types: `frontend/src/shared/api/types.ts`
- Success/error transformers: `frontend/src/shared/api/transformers.ts`
- Error-code vocabulary: `frontend/src/shared/api/error-codes.ts`
- Axios setup and interceptors: `frontend/src/shared/api/client.ts`, `interceptors.ts`
- Query retry policy: `frontend/src/shared/lib/queryClient.js`
- A representative service and mutation path: `frontend/src/shared/api/services/accountService.js` and `frontend/src/features/auth/api/useAuthMutations.js`
- Shared auth-form integration: `frontend/src/features/auth/model/useAuthFormCore.ts`

The existing backend snapshot is in [current-error-object-handling.md](../backend/current-error-object-handling.md). The next-step design for adapting the frontend is in [frontend_api_responce_error_refactor_plan.md](frontend_api_responce_error_refactor_plan.md).
