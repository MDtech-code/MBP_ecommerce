# Frontend API Response and Error Refactor Plan

> **Status:** plan for the frontend follow-up only. The backend error formatter refactor is already implemented on this branch in commit `6a452b9`; no frontend source is changed by this document.
>
> **Name note:** the filename keeps the requested spelling `responce`.

## 1. Goal and boundaries

Update the frontend API boundary so it can consume the backend's new error object inside the existing response envelope. Keep the successful-response contract and form-facing behavior stable while the transport adapter learns the new shape.

### In scope

- Parse the backend problem object at `errors`.
- Map `violations` into field-level and general errors.
- Preserve specific reason codes, public `extra`, request IDs, and rate-limit information.
- Support the previous `fields` / `non_fields` error object for a bounded transition if older backend instances may still respond.
- Keep most pages and forms on stable, frontend-facing normalized values.

### Out of scope

- Changing backend endpoints, business workflows, serializer rules, or the successful response payload.
- Rewriting every feature's form behavior or changing which messages the UI displays.
- Adding test files in this frontend refactor, per the current instruction. This document describes the contract and migration only.

The implementation should stay concentrated in the shared API boundary. A small number of existing feature hooks may need adjustment if their current direct reads cannot be supported by the adapter.

## 2. Backend response contract the frontend must consume

The backend keeps the outer envelope:

```json
{
  "success": false,
  "message": "Registration failed.",
  "data": null,
  "errors": {},
  "meta": {}
}
```

For a validation response, `errors` now has the following Problem Details-style shape:

```json
{
  "type": "https://bikexpress.com/problems/validation-error",
  "title": "Validation failed",
  "status": 400,
  "detail": "Registration failed.",
  "instance": "urn:uuid:<request-uuid>",
  "code": "validation_error",
  "violations": [
    {
      "source": { "pointer": "/email" },
      "code": "email_invalid_format",
      "message": "Enter a valid email address."
    },
    {
      "source": null,
      "code": "password_mismatch",
      "message": "The passwords do not match."
    }
  ],
  "extra": null
}
```

The example demonstrates the structure; the actual values depend on the error. A response does not need to contain both a field and a general violation.

An application conflict uses the same violation shape but a different family and HTTP status:

```json
{
  "type": "https://bikexpress.com/problems/conflict",
  "title": "Request conflicts with current state",
  "status": 409,
  "detail": "An account with this email already exists.",
  "code": "conflict_error",
  "violations": [
    {
      "source": null,
      "code": "email_already_exists",
      "message": "An account with this email already exists."
    }
  ],
  "extra": null
}
```

### Field and general errors

- **`errors.code` is the broad family**, such as `validation_error`, `conflict_error`, or `server_error`.
- **`violations[].code` is the specific cause**, such as `email_invalid_format`, `email_already_exists`, or a DRF validation code.
- A field issue uses `source: {"pointer": "/field_name"}`. The pointer is JSON Pointer: `~` is encoded as `~0`, `/` as `~1`, and array items include their numeric index.
- A general issue uses `source: null`. It can coexist with field violations.
- The backend emits a violation even for a general error that has no serializer field map.
- `errors.detail` is the problem-level summary; `violations` contains the actionable issues. The outer `message` remains the envelope/endpoint summary and is also the frontend's preferred fallback when present.

### Other backend details to preserve

- `errors.extra` carries public supplemental data. For application exceptions this comes from `client_extra`; internal diagnostics are not serialized.
- `errors.instance` is present when the request ID is a valid UUID and uses the `urn:uuid:` form. It can be omitted when there is no valid UUID.
- `meta.request_id` remains the raw request ID. `meta.rateLimit` retains `limit`, `remaining`, and `resetAt`.
- DRF response headers, including `Retry-After` on throttling responses, are preserved by the backend handler.
- DRF and unhandled 5xx details are sanitized by the backend; application exceptions may still provide their declared public message. Internal diagnostic context is not serialized. Clients should not expect a traceback or internal diagnostic.
- Successful responses keep the same outer keys and continue to use `errors: null`.

The backend source of truth is `backend/apps/core/api/error_formatters.py` plus `backend/apps/core/api/exceptions.py` and `backend/apps/core/api/views.py`. The [backend design document](../backend/backend_api_error_responce_refactor_plan.md) records the original design, and the [backend behavior snapshot](../backend/current-error-object-handling.md) describes the pre-refactor behavior.

## 3. Why the frontend needs an adapter change

The current [`types.ts`](../../frontend/src/shared/api/types.ts) only describes `errors.code`, `errors.fields`, and `errors.non_fields`. [`normalizeError()`](../../frontend/src/shared/api/transformers.ts) casts the response body to that old envelope and copies `errors` through; the cast does not convert a new problem object into the legacy shape.

Consequently, when the new backend response arrives:

- The outer `message`, status, `meta.request_id`, and structured `meta.rateLimit` can still be read.
- The broad `errors.code` remains available, but it is not the specific reason code.
- Reads of `errors.fields` and `errors.non_fields` return no field/general object because those keys are no longer in the new backend response.
- Specific reason codes are now in `errors.violations[].code`.
- Public application extras have moved from legacy `errors.non_fields.extra` to `errors.extra`.
- The legacy rate-limit fallback reads `errors.non_fields.message`; it should be updated to prefer `meta.rateLimit` and then use the new problem details/header if a fallback is needed.

This means updating only the TypeScript interface is insufficient. The adapter must convert runtime wire data, and direct consumers of the old normalized shape must either keep working through a compatibility facade or be migrated.

## 4. Recommended frontend boundary

### 4.1 Separate wire types from UI-facing normalized values

Add wire-level types for the new problem response, for example:

```ts
interface ApiViolation {
  source: { pointer: string } | null;
  code: string;
  message: string;
}

interface ApiProblem {
  type: string;
  title: string;
  status: number;
  detail: string;
  instance?: string;
  code: string;
  violations: ApiViolation[];
  extra: Record<string, unknown> | null;
}
```

For a compatibility window, type the raw envelope's `errors` as `ApiProblem | LegacyApiErrors | null`. Do not type the new wire problem as the legacy `{fields, non_fields}` object.

### 4.2 Normalize once, at `normalizeError()`

Keep `normalizeError()` as the one runtime boundary for Axios failures. It should safely recognize either wire shape, not rely on an unchecked cast to one shape. Preserve its current status flags, request ID, network-error behavior, and `rateLimit` result.

Recommended normalized outputs:

- Keep a canonical `problem`/wire-error property for code that needs `type`, `title`, `detail`, `instance`, `violations`, or root `extra`.
- Keep the existing form-facing access pattern available during the first migration: `fieldErrors`, `formError`, `formErrorCode`, and public `extra`.
- If retaining the existing `normalized.errors.fields` / `normalized.errors.non_fields` reads initially, construct them as an explicitly **frontend-normalized compatibility facade**. Do not pretend they are the raw backend shape; mark that facade for later removal.

This adapter-first strategy lets existing screens keep their current behavior while the frontend catches up with the new wire contract. It also provides a controlled path to move feature hooks toward `extractErrors()` rather than exposing backend keys throughout the UI.

### 4.3 Convert JSON Pointers carefully

For every field violation:

1. Parse the pointer into tokens and decode JSON Pointer escapes (`~1` to `/`, then `~0` to `~`).
2. Map a one-token pointer such as `/email` to the current form field key `email`.
3. Preserve nested object/list tokens; for example, `/items/0/quantity` must not lose the `0` index. Use a documented normalized path convention for flat form maps, while retaining the original pointer in the canonical `problem` data.
4. Group violations with the same pointer instead of discarding all but one. Existing controls can continue displaying the first `message` and `code`; retain the other messages in normalized data so the adapter does not silently lose them.

For `source: null`, collect general/form-level violations separately. The first general message/code can continue powering the current `formError` / `formErrorCode` interface; preserve the rest in normalized data. If no general violation exists, use the envelope message (or `errors.detail` when the envelope message is absent) as the fallback according to the current form policy.

### 4.4 Keep broad and specific codes distinct

Do not replace the broad family at `errors.code` with a violation code. Keep both levels available:

- family-level code: `errors.code`;
- reason-level code(s): `errors.violations[].code`.

Review [`interceptors.ts`](../../frontend/src/shared/api/interceptors.ts): its 401 exclusion currently reads `errors.code` and compares it with `INVALID_CREDENTIALS`. If a decision depends on a specific reason, read the normalized violation-code helper (and confirm the desired 401/refresh policy) rather than assuming that the family code is specific.

The current `ErrorCodeValue` union may also need a type adjustment: the backend can emit application family strings such as `infrastructure_error`, `internal_server_error`, `bad_gateway_error`, or `gateway_timeout_error`. Keep the known constants synchronized, but allow the wire type to represent a valid string that is not yet in the frontend constant list. `NonFieldCategory` describes the old shape and should only remain while legacy responses are accepted.

### 4.5 Preserve rate-limit handling

- Continue preferring the structured `meta.rateLimit` object, which is the authoritative backend value.
- Preserve the current `NormalizedError.rateLimit` fields so countdown hooks do not need to change.
- If structured metadata is absent, the adapter may fall back to the new general problem/violation text or the Axios `Retry-After` header. Do not rely only on the old `errors.non_fields.message` path.

## 5. Existing files and likely touch points

| File | Planned frontend treatment |
|---|---|
| `frontend/src/shared/api/types.ts` | Add `ApiProblem` / `ApiViolation`, a raw old/new error union while needed, and explicit normalized frontend-facing types. |
| `frontend/src/shared/api/transformers.ts` | Add runtime old/new parsing, pointer decoding/grouping, general violation extraction, code/extra mapping, and new rate-limit fallback logic. Keep success transformers unchanged. |
| `frontend/src/shared/api/error-codes.ts` | Keep product reason-code values stable; align family values with actual backend output and avoid claiming every possible backend string is known at compile time. Keep legacy category definitions only during the dual-read period. |
| `frontend/src/shared/api/interceptors.ts` | Make reason-code lookup explicit for 401 handling and allow the normalizer to see `Retry-After` if used as a fallback. Preserve the existing token-refresh flow otherwise. |
| `frontend/src/shared/api/index.js` | Export additional types/helpers only if the new adapter API needs them. |
| Feature hooks reading `.errors.fields` / `.errors.non_fields` | Inventory the call sites below. They can remain unchanged if the normalized compatibility facade preserves their needs; otherwise migrate them to shared helpers rather than parsing the wire problem in each feature. |
| `frontend/src/shared/api/client.ts`, service success extraction, successful response consumers | Expected to stay functionally unchanged. The backend outer envelope and success payload are not part of this error-format migration. |
| Auth form components and `useAuthFormCore.ts` | Expected to keep consuming `fieldErrors`, `formError`, and `formErrorCode`; avoid moving JSON Pointer parsing into React forms. |

Direct legacy-shape readers already present in the source include:

- **Address/profile:** `features/address/model/useAddressForm.js`, `features/profile/model/useProfileForm.js`, `features/profile/model/usePhoneVerification.js`, `features/profile/ui/AvatarModal.jsx`.
- **Security/auth:** `features/auth/model/useSecurityGate.js`, `useOTPEntryForm.js`, `useNewEmailOTPForm.js`, `useChangeEmailForm.js`, `useChangePasswordForm.js`, and `useDeleteAccountForm.js`.
- **Commerce/reviews:** `features/cart/model/useCart.js`, `features/order/model/useOrderDetail.js`, `entities/checkout/model/useCheckoutPayment.js`, `features/reviews/model/useProductReviews.js`, and `features/reviews/model/useMyReviews.js`.

This is an audit list, not a requirement to rewrite every UI file. The preferred outcome is that backend-specific wire parsing stays in `shared/api` and those hooks continue to receive stable normalized values.

## 6. Migration and deployment order

The error payload is a wire-contract change. The current frontend does not yet understand the new backend errors, so coordinate deployment rather than assuming backward compatibility.

1. Implement the frontend parser so it can read the **new** problem object and, if old backend instances may still be serving traffic, the **legacy** `{code, fields, non_fields}` object too.
2. Keep the success extractor, query behavior, and form-facing output stable while adding the new wire parser.
3. Exercise representative direct validation, application, DRF, 429, and 5xx responses against the normalized shape. Do not add a test file in this refactor per the current instruction.
4. Deploy the dual-read frontend before or atomically with the new backend response. If the backend has already been deployed, prioritize shipping the compatible frontend adapter.
5. Remove legacy types/parsing only after all deployed backend instances have stopped returning the old shape. Do not dual-write both shapes indefinitely.

## 7. Completion checklist

- The raw frontend types describe the backend problem object accurately.
- Both new and legacy payloads are handled during the chosen transition window.
- `/email` becomes the `email` field key; escaped tokens and nested/list pointers keep their meaning.
- Multiple same-field violations and multiple general violations are retained.
- `source: null` maps to form-level errors; field issues do not get mistaken for form errors.
- `errors.code` remains the family code; business/UI decisions read specific violation codes.
- `errors.extra`, `meta.request_id`, `meta.rateLimit`, and `Retry-After` remain accessible through normalized values.
- Existing forms continue receiving their current `fieldErrors`, `formError`, and `formErrorCode` interface.
- Raw `violations` and JSON Pointers do not leak into feature/UI code as a second ad hoc parser.
