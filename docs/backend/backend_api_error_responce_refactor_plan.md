# Backend API Error Response Refactor Plan

> **Status: proposal only — no refactor has been started.** This document records the intended design and file-by-file scope so the current behavior can be compared against the future implementation.
>
> **Naming note:** the filename uses the requested spelling `responce`.

## 1. Goal and boundaries

The goal is to replace the current split `errors.fields` / `errors.non_fields` representation with one durable, general error contract while keeping the API's existing outer response envelope and leaving business workflows alone.

The change should centralize how validation, application, DRF, and unexpected errors are represented. It should **not** require rewriting each endpoint, serializer, or service just because the error response format changes.

### In scope

- One stable error object inside the existing `errors` envelope key.
- A `violations` array for individual field and general issues.
- A single backend formatter used by direct view responses and exceptions handled globally.
- A small frontend transport-adapter update so existing form behavior can consume the new wire format.
- Tests for each error source and the compatibility boundary.

### Out of scope

- Changing routes, HTTP status policy, successful response payloads, registration business rules, serializer validation rules, auth behavior, database services, or rate-limit policy.
- Rewriting every endpoint or moving all domain logic into a new error framework.
- Treating this plan as implementation approval. No code change is implied until implementation is explicitly requested.

---

## 2. Proposed target contract

The **outer envelope stays**:

```json
{
  "success": false,
  "message": "Registration failed.",
  "data": null,
  "errors": {},
  "meta": {}
}
```

The contents of `errors` change from `{code, fields, non_fields}` to one problem object with a `violations` array:

```json
{
  "success": false,
  "message": "Registration failed.",
  "data": null,
  "errors": {
    "type": "https://api.example.test/problems/validation-error",
    "title": "Validation failed",
    "status": 400,
    "detail": "One or more fields need correction.",
    "instance": "urn:request:req-123",
    "code": "validation_error",
    "violations": [
      {
        "source": {"pointer": "/email"},
        "code": "invalid",
        "message": "Enter a valid email address."
      },
      {
        "source": {"pointer": "/password"},
        "code": "min_length",
        "message": "Password must be at least 8 characters."
      },
      {
        "source": null,
        "code": "invalid_credentials",
        "message": "Invalid email or password."
      }
    ],
    "extra": null
  },
  "meta": {"request_id": "req-123"}
}
```

The example uses a reserved example host, not a production URL. The final `type` URI namespace must be selected and kept stable before implementation.

### Meaning of each level

- **Outer `success`, `message`, `data`, and `meta`:** unchanged. The outer `message` remains the existing endpoint/envelope summary. `errors.detail` is the problem-level explanation; it can be more general than the endpoint's outer message and must not repeat every violation.
- **`errors.type`, `title`, `status`, `detail`, and `instance`:** standard Problem Details-style information, embedded inside this API's existing envelope. This is *Problem Details-inspired*, not a proposal to replace the whole response body or change the media type.
- **`errors.code`:** the broad application error family, preserving the current role of the top-level `errors.code` (for example, `validation_error`, `conflict_error`, or `server_error`).
- **`errors.violations`:** the list of actionable individual issues. Each item has a stable machine code and user-facing message. Field and general issues use the same item shape.
- **`errors.extra`:** a problem-level extension for safe, public supplemental data that currently travels through `client_extra` or public DRF response keys. It must never contain internal diagnostics or secrets.
- **`meta.request_id` and `X-Request-ID`:** retained. `instance` can identify the same occurrence as `urn:request:<request_id>`; that deliberate duplication should be documented for API consumers.

### Field and general violation rules

1. A field violation has `source: {"pointer": "/field_name"}`. The pointer is a JSON Pointer to the request property.
2. A general/non-field violation has the explicit `source: null` value. This plan chooses `null` over omitting `source` so consumers have one unambiguous rule.
3. Multiple errors for one field become multiple violation items with the **same pointer**. They are not collapsed to the first message.
4. Multiple general errors become multiple items with `source: null`.
5. A general error can coexist with field errors in the same list.
6. `violations` should be present on every structured error. When the exception has no more specific issue, emit one safe general violation rather than an empty array.
7. For nested input, pointer tokens must be escaped per JSON Pointer rules (`~` → `~0`, `/` → `~1`); arrays include their index (for example, `/items/0/quantity`).
8. `errors.status` must match the actual HTTP status. `errors.code` describes the family; `violations[].code` describes a specific cause.
9. A stable `type`/`title` mapping should be defined by problem family. The request's specific business code should not create a new `type` URI for every individual error.

### Remaining design choices to settle before coding

These are intentionally called out rather than hidden in implementation details:

- Final canonical URI namespace and title strings for `type` values.
- Whether `instance` is omitted or set to `null` if no request ID exists. The normal request path has a request ID, but the fallback behavior should still be explicit.
- One fallback code for a DRF detail without an explicit code. Current field and non-field formatters use different fallback strings (`error` vs `invalid`); the new violation formatter should choose and test one rule.
- Exactly which existing public `extra` values are needed by clients, then preserve only those at `errors.extra`.
- Whether the frontend should show every same-field message immediately or preserve all messages in normalized state while continuing to render the first one.

---

## 3. Migration from the current shape

The conversion is central and mechanical for most existing errors:

| Current shape | Target shape |
|---|---|
| `errors.code` | Retained as the problem-family `errors.code`. |
| `errors.fields.email.message/code` | One violation with `source.pointer: "/email"`, retaining its code and message. |
| `errors.fields.email.details[]` | One violation per detail, all with the same email pointer. Do not discard the list. |
| `errors.non_fields.message/code` | One `source: null` violation. |
| `errors.non_fields.extra.messages[]` | One `source: null` violation for each message. Do not keep a second, duplicate list under `extra.messages`. |
| `errors.non_fields.category` | Replaced by the problem family (`type`, `title`, `errors.code`, and HTTP status); do not repeat category on each violation. |
| `errors.non_fields.extra` / public DRF extras | Retained as vetted `errors.extra` extension data where clients need it. |
| `BaseAppError.client_extra` | Retained as vetted `errors.extra`; never merge `internal` into it. |
| HTTP response status | Unchanged; copied to `errors.status`. |
| `meta.request_id`, rate-limit metadata, headers | Retained. |

The formatter should recursively visit serializer error structures. It must distinguish a list of several `ErrorDetail` messages for one field from a list representing item-level errors in an array input. Configured DRF `NON_FIELD_ERRORS_KEY` values become general violations, not pointers to a fake field named `non_field_errors`.

---

## 4. What stays unchanged

### Backend behavior and files expected to stay as-is

| Area/file | Planned treatment | Reason |
|---|---|---|
| HTTP status policy | **Stay.** Do not change 400/401/403/404/409/422/429/5xx behavior as part of the schema migration. | Status semantics are separate from the JSON representation. |
| Successful response envelope and payloads | **Stay.** Keep `success`, `message`, `data`, and `meta`; successful `errors` remains `null`. | The refactor targets error representation, not success responses. |
| `backend/apps/core/api/mixins.py` | **Mostly stay.** Keep `APIResponseMixin` and its outer envelope keys. Only make a small adjustment if needed to keep direct responses typed/documented consistently. | It already builds the outer envelope; changing its keys would unnecessarily widen the migration. |
| `backend/apps/core/field_messages.py` | **Stay.** Keep wording and translations. Add messages only for real product needs. | Human-readable message content is not the structural problem being solved. |
| `backend/apps/core/error_codes.py` | **Stay as the code registry.** Preserve current values; add or deprecate codes only through the existing compatibility process. | Existing codes are public API values and frontend logic may depend on them. |
| Serializers and validators | **Stay.** Keep registration field rules and their validation codes. | The central formatter can convert DRF's current error structures to violations without changing validation logic. |
| Services and domain workflows | **Stay.** Continue raising `DomainError`, `ConflictError`, `InfrastructureError`, or other application exceptions. | Business rules should not know about JSON pointers or HTTP response serialization. |
| `backend/apps/core/middleware.py` | **Stay.** Continue generating `request.id` and `X-Request-ID`. | The new `instance` can use the existing request identity. |
| `backend/apps/core/throttles.py` | **Stay.** Keep the current source of `meta.rateLimit`. | Rate-limit tracking is orthogonal to the violation schema. The new handler must preserve this metadata consistently. |
| `backend/apps/core/logging.py`, `backend/config/logging.py`, `backend/apps/core/apps.py` | **Stay.** Retain request correlation, redaction, Sentry scrubbing, and monitor registration. Add tests around the refactored handler rather than replacing these systems. | Logging and monitoring are operational behavior, not part of the public error shape. |
| Endpoint URLs and service functions | **Stay.** No route-by-route rewrite is planned. | Most endpoints already delegate errors to `BaseAPIView` or the configured exception handler. |

### Registration rules that do not need rewriting

The following should continue to behave the same after the refactor:

- `RegisterSerializer` validation and field names;
- `FieldMessage` text and `ErrorCode` values such as `invalid_full_name`, `email_invalid_format`, and `password_mismatch`;
- password strength and confirmation rules;
- `register_user()` transactional behavior and its duplicate-email `ConflictError`;
- the HTTP status and success behavior of registration.

The output representation changes; the business meaning does not.

---

## 5. Backend files that need meaningful changes

### 5.1 New shared formatter module — `backend/apps/core/api/error_formatters.py`

**Proposed new file.** Move pure error-to-contract translation out of response dispatch and view methods into one formatter module. This is the central new piece.

Responsibilities:

- Convert DRF serializer errors recursively into `violations`.
- Convert field paths into escaped JSON Pointers.
- Recognize configured non-field keys and emit `source: null`.
- Preserve every message/code, including multiple messages for one field.
- Convert `BaseAppError`, DRF-native errors, and unhandled errors into one problem-object shape.
- Resolve problem family (`type`, `title`, and `errors.code`) and status summary from exception identity/status.
- Keep safe public extensions under `errors.extra` while excluding internal data.
- Provide pure functions with no logging or monitoring side effects, so they are straightforward to unit test.

This module can hold the family/status mappings currently embedded in `exceptions.py`. It should be the sole owner of wire-format rules; it should not become a new business-exception hierarchy.

### 5.2 `backend/apps/core/api/exceptions.py` — substantial refactor, not a blank replacement

This remains the configured `custom_exception_handler`, but its job becomes easier to trace:

1. Dispatch `BaseAppError`.
2. Ask DRF to handle recognized exceptions and preserve status/headers.
3. Handle exceptions DRF does not recognize as generic 500s.
4. Call the shared formatter for every branch.
5. Apply the existing logging/monitoring policy exactly once.
6. Build the unchanged outer envelope with the formatted `errors` problem object.

The current exception mapping, validation formatting, general formatting, and response construction are interleaved in this 577-line file. Those parts should be reorganized around the shared formatter, while the monitoring registry, logger policy, status/header behavior, and exception dispatch remain.

**It is the main backend file to rewrite substantially. It is not necessary to rewrite the application's error hierarchy or endpoint logic.**

### 5.3 `backend/apps/core/api/views.py` — update the shared direct-error entry points

Update the error methods to use the same formatter as the global handler:

- `error_response()` converts serializer/error data into the new problem object.
- `validate_request_or_400()` keeps its call pattern and request logging, but returns the new shape through `error_response()`.
- `app_error_response()` maps the application exception through the same formatter.
- `success_response()`, `created_response()`, `list_response()`, and `transform_payload()` remain functionally unchanged.

This is a central API helper change. Existing views that call these methods should not each need an independent formatter edit.

### 5.4 `backend/apps/core/exceptions.py` — remove wire-format coupling carefully

Keep the exception hierarchy and its useful state: `status_code`, category/default values, `message`, `code`, `client_extra`, `internal`, and `notify`.

The current `BaseAppError.to_envelope()` directly returns the old `non_fields` object. The new formatter should serialize the exception's attributes into the new problem object instead. Before removing or changing `to_envelope()`, search for all callers and retain a temporary compatibility method if any consumer still uses it. The preferred end state is that domain exceptions describe the error and the API formatter owns JSON serialization.

Do **not** turn services into DRF views or make service exceptions know about `source.pointer`.

### 5.5 `backend/config/settings.py` — expected to stay, with verification

Keep `REST_FRAMEWORK["EXCEPTION_HANDLER"]` pointing at the same handler path. No settings switch is needed if `custom_exception_handler` remains at that path.

Verify that the current throttle/renderer configuration still feeds metadata and JSON as expected. Do not add a separate `error_maps.py` or `response_metadata.py` solely to mirror existing responsibilities; mappings belong with the shared formatter, and metadata remains in the existing middleware/view/throttle layers.

### 5.6 Endpoint-specific exception catches — audit, do not mass-edit

`RegisterView` currently catches `DomainError` and returns `app_error_response()`. That bypasses the configured handler's `notify` and `internal` logging path. During implementation:

- Prefer allowing a `BaseAppError` to reach the global handler when the view has no endpoint-specific recovery behavior.
- Where a view genuinely needs to catch and return an error, use the same formatter and deliberately preserve the required logging/monitor behavior.
- Do not remove every catch mechanically; inspect each one for cleanup, rollback, or alternate response behavior.

Most endpoint code should continue calling `error_response()` or raising the same exceptions. Search for direct `Response({...})`, manual `errors` dictionaries, and imports of private formatter functions to catch exceptions to the central path.

---

## 6. Frontend files and expected impact

Changing the server's error JSON shape is a **wire-contract change**, so it is not literally backend-only. The frontend can nevertheless keep most form and mutation code stable if the shared API transformer absorbs the change.

| Frontend file | Planned treatment |
|---|---|
| `frontend/src/shared/api/types.ts` | Update the raw API error types to represent the new problem object and violation/source shape. Keep the normalized form-facing shape available so features do not depend directly on wire details. |
| `frontend/src/shared/api/transformers.ts` | Update error normalization to read `errors.violations`, map pointers to form field names, group multiple issues per field, and keep general issues separate. During a staggered migration it can read both old and new error shapes. |
| `frontend/src/shared/api/transformers.test.js` | Replace the current placeholder smoke test with cases for pointers, multiple same-field violations, general violations, mixed errors, network errors, and legacy/new payload handling if dual-read is chosen. |
| `frontend/src/shared/api/error-codes.ts` | Keep existing values stable. Update only if a code is deliberately added/deprecated, and verify the frontend/backend vocabularies together. |
| `frontend/src/shared/api/index.js` | Only update exports if the transformer/types API changes. |
| `frontend/src/shared/api/services/accountService.js` | Expected to stay: successful response extraction and Axios rejection flow do not depend on whether errors use `fields` or `violations`. |
| `frontend/src/features/auth/api/useAuthMutations.js` (`useRegister`) | Expected to stay: it remains the transport/mutation wrapper. |
| `frontend/src/features/auth/register/model/useRegisterForm.ts` (`useRegisterForm`) and `useAuthFormCore.ts` | Expected to stay if the transformer keeps returning the current normalized `fieldErrors`/`formError` interface. A small adjustment may be needed if the form should display all messages for one field instead of the first. |
| `frontend/src/pages/auth/register/ui/RegisterPage.tsx` | Expected to stay if it continues receiving the same form-facing error shape. Change only if we explicitly choose to render multiple server violations or alter form-level display policy. |

The low-change strategy is: **change the raw wire adapter, not every feature.** Keep `useRegister` distinct from `useRegisterForm`: the first transports the request; the second manages form behavior. Neither should need to know about JSON Pointers.

---

## 7. Test plan before any rollout

The new contract should be tested at both the formatter and response-handler boundaries. Tests are part of the refactor, not a later cleanup.

### Backend formatter tests

- One field violation and correct pointer.
- A field name containing `~` or `/` is escaped correctly.
- Multiple `ErrorDetail` messages for one field become separate violations with the same pointer.
- Nested object and array validation errors produce correct pointers, including array indices.
- Configured `NON_FIELD_ERRORS_KEY` becomes `source: null`.
- Field and general violations can coexist.
- A top-level non-field serializer error becomes one or more general violations.
- `BaseAppError` maps family and specific code to the intended levels.
- `client_extra` remains public under the chosen extension key; `internal` is never serialized.
- DRF-native parse/auth/permission/not-found/throttle exceptions map to stable family/type/title and retain their appropriate specific code.
- Unhandled exceptions produce a safe generic 500 in production mode.
- No exception traceback, raw `internal` data, or sensitive values leak into public `detail`, `message`, `violations`, or `extra`.

### Handler and envelope tests

- All error paths preserve `success: false`, `data: null`, the actual HTTP status, and the unchanged outer keys.
- `errors.status` matches the HTTP status.
- `errors.instance` and `meta.request_id` follow the agreed request-ID rule.
- Rate-limit metadata is present consistently wherever `_rate_limit_info` exists.
- DRF response headers, especially `Retry-After`, survive wrapping.
- Direct `BaseAPIView.error_response()` and raised `ValidationError` have the same `errors` schema.
- Direct `app_error_response()` and an uncaught `BaseAppError` have the same `errors` schema and explicitly tested logging/monitor behavior.
- `errors` remains `null` on successful responses.
- Any temporary old/new compatibility period has tests for both payload versions.

### Frontend transformer tests

- `/email` maps to the `email` field key.
- Nested pointers map to the agreed normalized field-name format.
- Multiple same-field violations are all retained in normalized data.
- `source: null` violations remain form-level errors and are not mistaken for field errors.
- Mixed field/general violations preserve both channels.
- Existing React form-facing fields remain usable without depending on the raw problem object.

---

## 8. Safe implementation and rollout order

A low-risk sequence is:

1. **Confirm the contract decisions** in section 2, especially `type` URIs, `instance` fallback, code fallbacks, and public `extra`.
2. **Add tests for the current behavior that must remain** (status codes, messages where contractual, request ID, rate-limit headers/metadata, logging/monitor rules). This gives a baseline before rewriting the formatter.
3. **Add the shared backend formatter and its unit tests** without changing endpoint business logic.
4. **Route both direct `BaseAPIView` errors and `custom_exception_handler` errors through it.** Verify serializer, custom app, DRF-native, and unexpected exception flows independently.
5. **Update frontend types and transformer tests.** Prefer a brief dual-read adapter for the old and new shapes if backend/frontend deploy separately.
6. **Switch backend error output to the new format.** Do not dual-write both `fields`/`non_fields` and `violations` indefinitely; choose a bounded compatibility window or a coordinated release.
7. **Run backend and frontend suites, inspect representative API responses, and compare old/new semantics.** Treat the implementation as incomplete until the contract tests pass and an endpoint-by-endpoint error-source audit is complete.
8. **Remove legacy frontend parsing only after no deployed server/client requires it.** Keep the [current-error-object-handling.md](current-error-object-handling.md) snapshot as historical documentation, not as the post-refactor contract.

If the frontend and backend are deployed atomically, the dual-read window can be shorter. If they are deployed independently, frontend dual-read first is safer. The correct sequence depends on release mechanics; the response format itself is a breaking change for clients that only understand `fields`/`non_fields`.

---

## 9. Expected change size

This is a **central contract refactor**, not a registration-form rewrite and not a rewrite of every backend endpoint.

### Substantial updates

- `backend/apps/core/api/exceptions.py` — reorganize the dispatcher around one formatter and one problem contract.
- New `backend/apps/core/api/error_formatters.py` — own field pointer generation, violation creation, family mapping, and safe problem construction.
- `backend/apps/core/api/views.py` — route direct validation/application errors through that formatter.
- `backend/apps/core/exceptions.py` — stop treating the legacy `non_fields` object as the canonical wire serialization, while retaining exception semantics.
- `frontend/src/shared/api/types.ts` and `transformers.ts` — parse the new wire format and retain the current normalized form-facing shape.
- Backend/frontend error tests — replace the current placeholder-only coverage with contract tests.

### Small or no updates expected

- `APIResponseMixin` and the outer response envelope;
- serializers, field validators, services, routes, and business rules;
- `ErrorCode` values and `FieldMessage` text;
- request-ID middleware, rate-limit throttle policy, logging/redaction, and Sentry setup;
- `useRegister`, `useRegisterForm`, `useAuthFormCore`, and the registration page, unless product behavior changes to render every violation.

So, the refactor is broader than changing one backend return statement because the current code has several error entry paths. But the work is concentrated in the shared API boundary. It should not become a mass rewrite of endpoint files.

---

## 10. Current branch safety and implementation gate

This is a plan only. It does not change the current backend or frontend behavior, create a pull request, or merge anything. Implementation should begin only after the contract and rollout choices above are confirmed. Any later implementation should first verify the active work branch and keep `develop` untouched until the refactor is reviewed and explicitly approved.
