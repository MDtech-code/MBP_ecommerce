# Current Backend Error-Object Handling

> **Purpose:** preserve a readable snapshot of how the backend currently builds, formats, logs, and returns errors before a larger contract refactor.
>
> **Snapshot scope:** the active branch `arena/f68b24d9-mbp-ecommerce`, as inspected on 2026-12-20. This document describes the code that exists on that branch; it does not implement or recommend the proposed future `violations`/Problem Details contract.

## 1. Executive summary

The current API uses a shared outer response envelope:

```json
{
  "success": false,
  "message": "A human-readable summary.",
  "data": null,
  "errors": {},
  "meta": {}
}
```

The HTTP status remains authoritative for transport semantics. `success` is calculated from that status: it is `true` for a 2xx response and `false` otherwise.

For validation and exception errors, the current inner `errors` convention is generally:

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

`fields` is a map keyed by the serializer field name. `non_fields` is one object for an error that is not assigned to a serializer field. The current contract does **not** use a top-level `errors` array, JSON Pointers, or the Problem Details properties `type`, `title`, `status`, `detail`, and `instance`.

There are two main ways an error response is produced:

1. **The view returns an error response itself.** `BaseAPIView.error_response()` formats serializer errors; `BaseAPIView.app_error_response()` formats a `BaseAppError`. These are normal returned `Response` objects, so the global exception handler does not run.
2. **An exception escapes the view.** DRF calls `custom_exception_handler()`, configured in `backend/config/settings.py`. The handler treats application exceptions, DRF-recognized exceptions, and unrecognized exceptions in separate branches.

That distinction matters: the response envelope is similar across those routes, but their formatting inputs, metadata, headers, and logging behavior are not identical.

---

## 2. Request-to-response flow

```text
Incoming request
    │
    ├─ RequestIDMiddleware
    │    ├─ assigns request.id
    │    ├─ sets request ID in the logging context
    │    └─ adds X-Request-ID to the outgoing Django response
    │
    └─ DRF API view
         │
         ├─ View returns a normal success Response
         │    └─ BaseAPIView / APIResponseMixin builds the envelope
         │
         ├─ View returns error_response(...) or app_error_response(...)
         │    └─ A normal Response is returned; custom_exception_handler is bypassed
         │
         └─ Exception escapes the view
              └─ custom_exception_handler
                   ├─ BaseAppError → application-error branch
                   ├─ DRF-recognized exception → DRF normalization branch
                   └─ other Exception → generic 500 branch
```

The configured handler is a **DRF exception handler**, not a universal Django response middleware. It handles exceptions DRF passes to it while processing a DRF view. It does not by itself guarantee that admin pages, schema/documentation views, GraphQL, URL-resolver failures, middleware failures, or arbitrary non-DRF Django views use this JSON envelope.

---

## 3. Outer response envelope

`backend/apps/core/api/mixins.py` defines the general response builder used by `BaseAPIView`.

| Key | Current meaning |
|---|---|
| `success` | `200 <= status_code < 300`; computed from the HTTP status. |
| `message` | Human-readable response summary. It can be a view-supplied summary, an exception message, a status-based fallback, or `null` if a caller builds a response without one. |
| `data` | Success payload. Error builders normally set it to `null`. |
| `errors` | `null` for success; usually the current `{code, fields, non_fields}` object for structured errors. Some direct error responses intentionally leave it `null`. |
| `meta` | Optional pagination or other response metadata, augmented with request ID and, where available, rate-limit information. |

A serializer validation error returned by the registration view is representative of the current shape:

```json
{
  "success": false,
  "message": "Registration failed.",
  "data": null,
  "errors": {
    "code": "validation_error",
    "fields": {
      "full_name": {
        "message": "Please enter your full name (first and last name).",
        "code": "invalid_full_name"
      }
    },
    "non_fields": null
  },
  "meta": {
    "request_id": "<request UUID>"
  }
}
```

The example illustrates the structure; the actual text and field errors depend on the submitted data and serializer validation.

### What `errors` can contain today

`errors` is not guaranteed to be an object on every error response:

- Successful `BaseAPIView` responses normally contain `"errors": null`.
- `BaseAPIView.error_response(errors=None)` also produces `"errors": null`, even though the HTTP status can be 4xx or 5xx.
- When serializer errors are provided, the error formatter creates `{code, fields, non_fields}`.
- A `BaseAppError` creates `{code, fields: null, non_fields: {...}}`.
- A DRF-recognized or unhandled exception is wrapped into `{code, fields: null, non_fields: {...}}`.

This is an important detail to retain when describing the *actual* contract: `errors` is usually structured, but the response builder permits it to be absent as `null`.

---

## 4. Field errors and serializer validation

### 4.1 Where serializer errors enter the envelope

`BaseAPIView.error_response()` calls `_format_drf_errors()` with its default category, `validation`. The same route is used by `validate_request_or_400()` after `serializer.is_valid()` returns false.

`validate_request_or_400()`:

1. Calls `serializer.is_valid()` without `raise_exception=True`.
2. Returns `None` when the serializer is valid.
3. Logs a warning containing the supplied message, request ID, and `serializer.errors` when invalid.
4. Returns `error_response()` using the supplied outer message and HTTP 400.

The registration endpoint in `backend/apps/accounts/views/auth.py` uses this helper. Other views also call `error_response()` directly after checking `serializer.is_valid()`.

### 4.2 Current field shape

For each top-level serializer field, the formatter emits:

```json
{
  "message": "The first message for this field.",
  "code": "the-first-message-code"
}
```

If DRF supplied several messages for that field, it keeps the first message and first code at the normal location and adds `details` containing **all** messages, including the first:

```json
{
  "message": "The first password rule was not met.",
  "code": "password_too_weak",
  "details": [
    {"message": "The first password rule was not met.", "code": "password_too_weak"},
    {"message": "The second password rule was not met.", "code": "password_too_weak"}
  ]
}
```

The `details` array is only added when there is more than one message. For a single message, only `message` and `code` appear.

At the `errors` level, validation output is:

```json
{
  "code": "validation_error",
  "fields": {
    "<serializer_field>": {
      "message": "...",
      "code": "..."
    }
  },
  "non_fields": null
}
```

An empty `fields` map is emitted as `null`, not `{}`.

### 4.3 Where field messages and field codes come from

These are separate concerns in the current code:

- `backend/apps/core/field_messages.py` centralizes reusable, translatable human messages such as required email, invalid email, and password length text.
- `backend/apps/core/error_codes.py` contains machine-readable string values. Validators and serializers can attach those as DRF `ErrorDetail.code` values.
- DRF itself supplies codes such as `required`, `invalid`, and `min_length` for built-in field validation when no project-specific code is supplied.
- `_extract_error_detail()` converts a DRF `ErrorDetail` to `{message, code}`. For a non-`ErrorDetail` value it stringifies the value and uses the fallback code `error`.

For example, `RegisterSerializer` uses `FieldMessage` for some messages, delegates custom validation to `apps/accounts/validators.py`, and maps password confirmation errors to the `confirm_password` field in `apps/accounts/serializers/password_checks.py`.

### 4.4 Cross-field validation can still become a field error

The current design does not require every cross-field rule to become a general/non-field error. The registration serializer maps a password mismatch to `confirm_password`, with code `password_mismatch`. That is intentionally addressable by the form as a field error.

If a serializer instead raises a plain serializer-level `ValidationError` without a field key, DRF normally places it under its configured `NON_FIELD_ERRORS_KEY` (default: `non_field_errors`). `_format_validation_errors()` recognizes that key and puts its contents in `errors.non_fields`.

### 4.5 Multiple non-field validation messages

For a validation error under the non-field key, the current shape is:

```json
{
  "category": "validation",
  "message": "The first general validation message.",
  "code": "the-first-code",
  "extra": null
}
```

When DRF supplies more than one message, the first remains in `message` and `code`, while the complete set is placed in `extra.messages`:

```json
{
  "category": "validation",
  "message": "The first general validation message.",
  "code": "the-first-code",
  "extra": {
    "messages": [
      {"message": "The first general validation message.", "code": "the-first-code"},
      {"message": "Another general validation message.", "code": "another_code"}
    ]
  }
}
```

The formatter also treats a top-level list as non-field validation output. A top-level string becomes a non-field validation object whose code is `validation_error`.

### 4.6 Current nesting limitation

The current validation formatter handles top-level fields and lists of messages. It does not recursively flatten nested serializer error dictionaries. A nested dictionary passed as one field's value reaches the scalar detail converter, where it can be stringified and assigned the fallback code `error`. Nested serializers should therefore not be assumed to produce a fully recursive field-error map under this implementation.

---

## 5. General/non-field errors

In this API, a **non-field error** means an error represented outside the serializer-field map. The current wire location is `errors.non_fields`, a single object or `null`—not an array.

The object normally has these keys:

```json
{
  "category": "domain",
  "message": "A user-facing explanation.",
  "code": "a-machine-readable-code",
  "extra": null
}
```

The exact `category`, `message`, `code`, and `extra` source depends on the error path:

| Error path | `category` | Message/code source | `extra` source |
|---|---|---|---|
| Serializer-level validation | `validation` | First DRF validation message and its `ErrorDetail.code` (or a formatter fallback). | `null`, or `{"messages": [...]}` for multiple messages. |
| `BaseAppError` | Exception class category, commonly `domain` or `system`. | Exception's public `message` and `code`. | `BaseAppError.client_extra`, passed through as the public `extra` value. |
| DRF-native non-validation exception | `request` for 4xx; `system` for 5xx. | DRF response `detail` and its code where available; otherwise a status-based summary/family. | Other public keys in DRF's response body, or a structured `detail`. |
| Unhandled exception | `unexpected` | Generic server summary in production; `str(exc)` in `DEBUG`. Code is `server_error`. | `null`. |

`fields` and `non_fields` solve different jobs in the current contract: a field error is associated with a serializer field name, while `non_fields` carries the one general error object. The current response does not add a `source` pointer to either kind.

---

## 6. Custom application exceptions

### 6.1 Exception hierarchy and public serialization

`backend/apps/core/exceptions.py` defines exceptions that application services can raise without importing DRF response classes.

| Class/family | Default category | Default status | Default notification behavior |
|---|---:|---:|---|
| `BaseAppError` | `unexpected` | 500 | `False` |
| `DomainError` | `domain` | 400 | `False` |
| `InfrastructureError` | `system` | 503 | `True` |
| `InternalServerError` | inherited `system` | 500 | inherited `True` |
| `BadGatewayError` | inherited `system` | 502 | inherited `True` |
| `GatewayTimeoutError` | inherited `system` | 504 | inherited `True` |

`DomainError` accepts only 400, 401, 403, 404, 409, and 422. Concrete subclasses such as `AuthenticationRequiredError`, `PermissionDeniedError`, `NotFoundError`, `ConflictError`, and `UnprocessableEntityError` declare their own default status and code.

`BaseAppError` stores:

- `message`: public human-readable text, defaulting to the exception class's `default_message`;
- `code`: the more specific reason code, defaulting to `default_code`;
- `client_extra`: extra data intended for the client;
- `internal`: diagnostic context used by the exception-handling/logging path, not included by `to_envelope()`;
- `notify`: whether the central exception handler should notify monitors and log at error level.

`BaseAppError.to_envelope()` returns exactly:

```json
{
  "category": "domain",
  "message": "...",
  "code": "...",
  "extra": null
}
```

It does not serialize `internal`. `client_extra`, by contrast, is serialized directly as `extra`; callers must keep that value suitable for clients.

### 6.2 The two code levels in a custom application error

A custom exception response has both `errors.code` and `errors.non_fields.code`:

- `errors.code` names the **error family**. `_app_error_family()` uses a concrete exception class's `default_code` when it is more specific than `domain_error`. For a bare `DomainError`, it derives the family from status; a 400 maps to `domain_error`, while 409 and 422 map to their status families.
- `errors.non_fields.code` is `exc.code`, which can name the **specific business reason** supplied at the raise site.

Therefore the family code and reason code can differ. For example, a bare `DomainError` with status 409 and code `email_already_exists` can have `errors.code == "conflict_error"` and `errors.non_fields.code == "email_already_exists"`.

This distinction also explains why the exception handler does not simply copy `exc.code` into the top-level `errors.code`.

### 6.3 How a `BaseAppError` becomes a response

There are two routes:

1. **Uncaught exception:** `custom_exception_handler()` recognizes `BaseAppError` before invoking DRF's default exception handler. It logs/monitors according to `notify`, calls `build_envelope_from_exception()`, and uses `_build_response()`.
2. **Caught and returned by a view:** `BaseAPIView.app_error_response()` builds the same general `{code, fields, non_fields}` error shape using `APIResponseMixin` and returns it normally. Since the exception is caught, `custom_exception_handler()` does not see it.

The second route has an operational consequence: `app_error_response()` itself does not log the exception, inspect `internal`, or honor `notify`. The registration view currently catches `DomainError` and returns `self.app_error_response(exc=exc)`, so that particular custom-error path bypasses the central handler's logging/monitor behavior.

### 6.4 Registration example: invalid fields versus duplicate email

Registration demonstrates both error families:

- Input validation fails in `RegisterSerializer`; `validate_request_or_400()` returns a 400 with `errors.code == "validation_error"`, field errors in `fields`, and usually `non_fields: null`.
- `register_user()` raises `ConflictError` for a duplicate email. `RegisterView` catches it as `DomainError` and calls `app_error_response()`. The result is a 409 with `fields: null` and a domain error object in `non_fields`.

An illustrative duplicate-email response is:

```json
{
  "success": false,
  "message": "An account with this email already exists.",
  "data": null,
  "errors": {
    "code": "conflict_error",
    "fields": null,
    "non_fields": {
      "category": "domain",
      "message": "An account with this email already exists.",
      "code": "conflict_error",
      "extra": null
    }
  },
  "meta": {
    "request_id": "<request UUID>"
  }
}
```

---

## 7. DRF-recognized exceptions

### 7.1 Configuration and dispatch

`backend/config/settings.py` configures:

```python
REST_FRAMEWORK = {
    # ...
    "EXCEPTION_HANDLER": "apps.core.api.exceptions.custom_exception_handler",
}
```

For an exception that is not a `BaseAppError`, the custom handler calls DRF's `rest_framework.views.exception_handler(exc, context)`. When DRF recognizes it, that produces a response containing status, public error data, and possibly headers. The custom code then wraps and normalizes that response.

The handler distinguishes validation from other errors by exception class—not merely by status code. HTTP 400 can mean serializer validation, malformed request content, or a business-rule error, so the status alone is not treated as proof that an error is a field validation error.

### 7.2 Error-family mappings

`_resolve_error_family()` walks the exception class's method-resolution order and uses these mappings before falling back to status:

| Exception identity | Top-level `errors.code` |
|---|---|
| DRF `ValidationError` | `validation_error` |
| DRF `ParseError` | `parse_error` |
| DRF `NotAuthenticated`, `AuthenticationFailed` | `authentication_error` |
| DRF `PermissionDenied` | `permission_error` |
| DRF `NotFound` or Django `Http404` | `not_found` |
| DRF `MethodNotAllowed` | `method_not_allowed` |
| DRF `NotAcceptable` | `not_acceptable` |
| DRF `UnsupportedMediaType` | `unsupported_media_type` |
| DRF `Throttled` | `rate_limit_exceeded` |
| Django `PermissionDenied` | `permission_error` |

Walking the MRO lets subclasses inherit a mapping—for example, subclasses of DRF `AuthenticationFailed` do not each need their own entry.

If no class mapping matches, `_status_to_error_code()` is the fallback:

| HTTP status | Fallback code |
|---:|---|
| 400 | `bad_request` |
| 401 | `authentication_error` |
| 403 | `permission_error` |
| 404 | `not_found` |
| 405 | `method_not_allowed` |
| 406 | `not_acceptable` |
| 409 | `conflict_error` |
| 415 | `unsupported_media_type` |
| 422 | `unprocessable_entity_error` |
| 429 | `rate_limit_exceeded` |
| 500, 503, or any unmapped status | `server_error` |

The **non-field** code may be different from this top-level family. For a DRF exception it can come from the DRF `ErrorDetail.code` or an explicit string `code` in DRF's public response data.

### 7.3 DRF error categories and message selection

The handler assigns a category as follows:

- DRF `ValidationError` → `validation`;
- a DRF-handled status of 500 or higher → `system`;
- any other DRF-handled exception → `request`.

For the outer `message`, `_exception_message()` uses a plain string `exc.detail` when available, except that validation errors and 5xx errors deliberately use a status summary. If it cannot get a usable exception message, it falls back to `_status_to_message()`.

The current status-message helper has explicit text for 400, 401, 403, 404, 405, 409, 422, 429, 500, and 503. Other statuses fall back to `"Request failed."` unless the exception itself supplies a usable message.

### 7.4 General DRF error `extra`

For non-validation DRF errors, `_format_general_error()` does **not** interpret arbitrary public response keys as serializer fields. It produces `fields: null` and one `non_fields` object.

When DRF's response data is a dictionary:

- `detail` is used as the non-field message if it is a string-like value;
- an explicit string `code` can replace the non-field code;
- other public keys are copied under `extra`;
- a structured, non-string `detail` is kept under `extra.detail`, while the non-field message uses a status summary;
- a non-string `code` is retained under `extra.code` rather than treated as a machine-readable code.

When there is no usable detail, the non-field message/code fall back to the supplied status summary and top-level family code. Empty `extra` becomes `null`.

For DRF exceptions, the handler also copies headers from DRF's response onto the new wrapped response. This matters for headers such as `Retry-After` on throttling responses.

### 7.5 Django and DRF validation exceptions are not interchangeable

DRF's default exception handler recognizes DRF `APIException`-family errors, plus Django `Http404` and Django `PermissionDenied`. An arbitrary `django.core.exceptions.ValidationError` raised directly from a view/service is not automatically a DRF validation response and can fall through to the unhandled-exception branch.

A Django `ValidationError` raised while a DRF serializer is validating a field is a different situation: DRF serializer validation catches/converts it into serializer errors, which can then be formatted as field errors. The context in which the exception is raised matters.

---

## 8. Unhandled exceptions

If DRF's default exception handler returns `None`, `custom_exception_handler()` treats the exception as unhandled:

1. It calls the registered monitors.
2. It logs at `ERROR` with `exc_info=True` and the request ID.
3. It returns HTTP 500 with `success: false`, `data: null`, top-level `errors.code: "server_error"`, `fields: null`, and a `non_fields` object whose category is `unexpected`.

In production (`DEBUG == False`), the non-field message is the generic 500 message. In debug mode, `_non_fields_unexpected()` uses `str(exc)` in the response. The outer `message` still uses the generic status summary because the fallback response does not pass the exception text to `_build_response()`.

The handler is only the **unhandled branch for exceptions DRF actually sends to this handler**. An error occurring before a DRF view is entered, or outside DRF request handling, is not automatically transformed by this code.

---

## 9. Request metadata, rate limits, and logging

### 9.1 Request ID

`backend/apps/core/middleware.py` contains `RequestIDMiddleware`. It assigns a UUID to `request.id`, sets the logging context through `apps.core.logging`, and adds `X-Request-ID` to the outgoing response.

This request ID can appear in both places:

- the HTTP response header `X-Request-ID`;
- the JSON envelope at `meta.request_id`.

`backend/apps/core/logging.py` provides the context variable and filter used to attach request IDs to log records. It also defines sensitive-data redaction helpers used by configured logging handlers and Sentry callbacks.

### 9.2 Rate-limit metadata

`backend/apps/core/throttles.py` defines `RateLimitInfoMixin`, used by the project's custom anonymous and authenticated-user throttles. It records the strictest throttle information on `request._rate_limit_info`:

```json
{
  "limit": 1000,
  "remaining": 42,
  "resetAt": "<UTC ISO-8601 timestamp>"
}
```

The public key is named `meta.rateLimit` (camel case). The payload builders calculate `resetAt` from the stored timestamp in UTC.

Metadata behavior depends on the response path:

| Response path | Request ID in `meta` | `meta.rateLimit` handling |
|---|---|---|
| `BaseAPIView` success, `error_response()`, or `app_error_response()` | Added by `BaseAPIView.transform_payload()` when `request.id` exists. | Added when `_rate_limit_info` exists. Existing pagination/custom `meta` is retained and augmented. |
| Uncaught `BaseAppError` | `_build_response()` includes `request_id`, including a `null` value if unavailable. | The handler does not pass `request` into `_build_response()` on this branch, so rate-limit metadata is not added here. |
| DRF-recognized exception | `_build_response()` includes `request_id`. | The handler passes `request`, so available rate-limit information is added. DRF headers are also copied. |
| Unhandled exception | `_build_response()` includes `request_id`. | The fallback call does not pass `request`, so rate-limit metadata is not added here. |

### 9.3 Where metadata logic lives

There is no `response_metadata.py` module in the current repository tree. Metadata responsibility is currently split between:

- `RequestIDMiddleware` for generating the request ID and response header;
- `BaseAPIView.transform_payload()` for metadata on normal `BaseAPIView` responses;
- `_build_response()` in `apps/core/api/exceptions.py` for exception responses;
- `RateLimitInfoMixin` for attaching rate-limit state to the request;
- view-level code and pagination helpers for metadata such as `meta.pagination`.

The normal-response and exception-response paths therefore have separate response-building code.

---

## 10. File-by-file responsibilities

### 10.1 The `backend/apps/core/api/` folder

| File | Responsibility in the current architecture |
|---|---|
| `backend/apps/core/api/exceptions.py` | The configured global DRF exception handler. Recognizes `BaseAppError`, delegates other exceptions to DRF, formats validation and general errors, maps exception/status families to codes, builds exception envelopes, logs, and notifies monitors. |
| `backend/apps/core/api/views.py` | `BaseAPIView`, the shared API view layer. Supplies success/list/created/error/application-error helpers, serializer validation helper, and request/rate-limit metadata injection. |
| `backend/apps/core/api/mixins.py` | `APIResponseMixin`, the normal returned-response builder. Creates `success`, `message`, `data`, `errors`, and `meta` from a status and supplied values; exposes a payload hook and optional headers/`included`. |

These files have deliberately different roles: `mixins.py` builds responses a view returns, while `exceptions.py` builds responses for exceptions DRF passes to the global handler.

### 10.2 Other core files that participate

| File | Responsibility |
|---|---|
| `backend/apps/core/exceptions.py` | Transport-independent application exception classes and the public serialization method `BaseAppError.to_envelope()`. Defines domain/infrastructure categories, statuses, default codes/messages, and notify defaults. |
| `backend/apps/core/error_codes.py` | Project's Python constants for machine-readable error-code strings: broad families and domain-specific reasons. The handler and serializers use these values. This is a plain constants class, not runtime validation of every emitted string. |
| `backend/apps/core/field_messages.py` | Reusable, translatable human-readable messages used by serializers/validators. It is a message registry, not the error-envelope formatter. |
| `backend/apps/core/middleware.py` | Request UUID lifecycle and `X-Request-ID` response header. |
| `backend/apps/core/throttles.py` | Custom throttle mixin that captures limit, remaining count, and reset time for response metadata. |
| `backend/apps/core/logging.py` | Request-ID logging context, sensitive-data redaction, log filters/formatting, and Sentry payload scrubbing helpers. |
| `backend/apps/core/apps.py` | When `SENTRY_DSN` is configured, registers `sentry_sdk.capture_exception` as a monitor for the custom exception handler. |
| `backend/apps/core/permissions.py` | Custom DRF permission classes. Returning `False` causes DRF to raise a recognized permission exception, which then follows the DRF exception branch unless a view handles it itself. |
| `backend/apps/core/pagination.py` | Parses pagination query parameters and builds pagination metadata. Some views turn invalid parameters into a direct `error_response()` without a structured `errors` object. |
| `backend/config/settings.py` | Registers `custom_exception_handler`, JSON rendering, default permissions/authentication, and throttle classes/rates. |
| `backend/config/logging.py` | Configures logging handlers, context/redaction filters, and Sentry initialization hooks. |

### 10.3 Registration files illustrating the complete path

| File | Role in registration errors |
|---|---|
| `backend/apps/accounts/serializers/auth.py` | Declares registration fields and field-specific messages; runs field and serializer validation. |
| `backend/apps/accounts/validators.py` | Performs domain validation and can raise Django `ValidationError` with project-specific codes. |
| `backend/apps/accounts/serializers/password_checks.py` | Converts password-strength and password-confirmation failures into DRF serializer errors associated with `password` or `confirm_password`. |
| `backend/apps/accounts/views/auth.py` | Uses `validate_request_or_400()` for field validation and catches `DomainError` to call `app_error_response()`. |
| `backend/apps/accounts/services/registration.py` | Performs user creation and raises `ConflictError` for a duplicate email. It does not build an HTTP response. |

### 10.4 Error-code and frontend references

- `frontend/src/shared/api/error-codes.ts` is the frontend's separate code vocabulary; it is not used by the backend formatter.
- `frontend/src/shared/api/transformers.ts` currently reads `errors.fields` and `errors.non_fields`. Its `extractErrors()` exposes each field's `message` and `code`, and exposes the non-field message/category/extra for form-level handling. The backend can include a field's `details` array, but the current extraction shape uses the ordinary first `message`/`code` pair.

That is the existing frontend coupling to preserve or deliberately adapt during a future contract change.

---

## 11. Current behavior and implementation caveats to retain

These are observations about the checked-in implementation, not proposed changes:

1. **There are two response builders.** Normal view responses go through `APIResponseMixin`; exception responses go through `_build_response()`. They share the envelope names but do not share one implementation.
2. **A returned error response bypasses the global exception handler.** Direct serializer errors and `app_error_response()` do not automatically receive handler logging/monitor behavior.
3. **Registration catches `DomainError` locally.** Duplicate-email errors use `app_error_response()`, so `BaseAppError.notify` and `internal` are not processed by the central handler on that route.
4. **Some direct error responses have no inner error object.** Calling `error_response()` without `errors` produces `errors: null`; invalid pagination and similar checks use this style in existing views.
5. **Field error details are partly preserved.** The backend keeps multiple messages under `details`; the current shared frontend extraction shape reads the first `message` and `code` for its ordinary field error model.
6. **Nested serializer errors are not recursively normalized.** A nested dict can be stringified as one field detail rather than mapped to nested field paths.
7. **The error-code constants are a convention, not an enforced registry.** `ErrorCode` is a plain class; a caller can still pass a string outside it, and DRF can emit its own standard detail codes.
8. **`client_extra` is public.** It is copied to `errors.non_fields.extra`; do not put secrets or internal diagnostics there.
9. **Debug-mode unexpected errors are more revealing.** With `DEBUG=True`, the unhandled branch returns `str(exc)` in `errors.non_fields.message`.
10. **A 5xx disclosure edge should be remembered.** `_exception_message()` hides the exception's text from the *outer* message for 5xx DRF exceptions, but `_format_general_error()` can still use a string `detail` from DRF's response as `errors.non_fields.message`. Do not infer from the outer-message logic alone that every DRF 5xx detail is hidden.
11. **Status-code fallbacks are not completely symmetrical.** `_status_to_error_code()` has entries for 406 and 415, while `_status_to_message()` does not; an exception without its own usable string detail can therefore receive the generic message for those statuses.
12. **Contract test coverage is limited.** No dedicated tests for the custom exception formatter/envelope were found in the current backend test tree. `backend/apps/core/tests/test_foundation.py` is a placeholder smoke test, so this document records behavior from source inspection rather than a comprehensive test-verified guarantee.
13. **The handler is DRF-scoped.** It cannot normalize failures that never enter DRF's exception-handling lifecycle.

---

## 12. Modules mentioned in planning but absent from this branch

A repository-wide search of the active branch found no backend `error_maps.py` and no `response_metadata.py`.

The closest existing equivalents are:

- **Error-family and status maps:** `_DRF_ERROR_FAMILIES`, `_DJANGO_ERROR_FAMILIES`, `_status_to_error_code()`, `_status_to_message()`, and `_resolve_error_family()` in `backend/apps/core/api/exceptions.py`.
- **Application error classes:** `backend/apps/core/exceptions.py`.
- **Code constants:** `backend/apps/core/error_codes.py`.
- **Response metadata:** `BaseAPIView.transform_payload()` and `_build_response()`, with request identity supplied by `backend/apps/core/middleware.py` and rate-limit information supplied by `backend/apps/core/throttles.py`.

So those names should not be treated as current modules or as the current source of truth for this branch.

---

## 13. A compact mental model

When tracing an error, ask these questions in order:

1. **Was an error `Response` returned, or did an exception escape?** A returned response bypasses `custom_exception_handler()`.
2. **If it was returned, which helper was used?** `error_response()` means the supplied object is treated as validation data by default; `app_error_response()` means a `BaseAppError` is placed under `non_fields`.
3. **If an exception escaped, is it a `BaseAppError`?** It gets the custom application-error branch first.
4. **Otherwise, does DRF recognize it?** If yes, its identity/status/detail are normalized into a request, validation, or system error.
5. **If DRF does not recognize it, it becomes the generic unexpected 500 branch.**
6. **Finally, check the response path for metadata and logging.** Request ID is generally present; rate-limit metadata and exception monitoring depend on which branch handled the error.

This is the current architecture snapshot to compare against any later contract redesign.
