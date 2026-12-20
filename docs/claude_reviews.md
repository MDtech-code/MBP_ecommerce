# Review of the Custom Response & Error Contract: Concerns to Verify

**Audience:** the agent that has the full repository.
**Author:** Claude, working from pasted file contents only (no repo access).
**Mode:** VERIFICATION ONLY. Do not modify any code in this pass.

---

## 0. How to use this document

1. I only saw the files listed in section 1. I could be wrong about anything that depends on code I did not see. **Do not trust my claims. Reproduce each one yourself.**
2. For every concern (C1, C2, ...), follow its **Verify** steps, then record a verdict:
   - `CONFIRMED`: reproduced, with evidence
   - `PARTIAL`: true only under some conditions (state them)
   - `REFUTED`: false, with the code or output that disproves it
   - `CANNOT TELL`: needs information you don't have (say what)
3. Evidence means `file:function` plus command output or test output. "Looks fine" is not evidence.
4. Where I give a **Suggested fix**, treat it as a proposal for the owner to approve. Do not apply it.
5. When finished, fill in the report table in section 5.

---

## 1. What I saw and what I did not see

**Seen (pasted contents):**
- `apps/core/exceptions.py`
- `apps/core/api/exceptions.py`
- `apps/core/api/views.py`
- `apps/core/api/mixins.py`
- `apps/core/error_codes.py`
- `RequestIDMiddleware` (file path unknown to me)
- `SensitiveDataFilter` and `ExtraFieldsFormatter` (file path unknown to me)
- `settings.py` (Django settings, partial view)

**NOT seen. Please open these and use them to settle the `CANNOT TELL` items:**
- `config/urls.py` (look for `handler404` / `handler500`, and the GraphQL route)
- `config/logging.py` (the `LOGGING` dict: where the filter and formatter are attached)
- `apps/core/throttles.py` (where `_rate_limit_info` is set)
- Every `AppConfig.ready()` (is `register_monitor` called anywhere?)
- Concrete exception subclasses defined inside feature apps (`apps/*/exceptions.py`)
- Existing tests for the handler

---

## 2. Summary table

| ID | Concern | Severity | Needs code I haven't seen? |
|----|---------|----------|---------------------------|
| C1 | Duplicate `ErrorCode` attribute with two different values | High | No |
| C2 | Handler logs the same exception twice at ERROR | High | No |
| C3 | `SensitiveDataFilter` doesn't actually protect secrets | High | Yes (LOGGING) |
| C4 | Top-level `errors.code` may collapse into the specific code | Medium (design question) | Yes (app subclasses) |
| C5 | Nested serializer errors turn into `str(dict)` | Medium | No |
| C6 | `rateLimit` meta missing on raised app errors | Medium | Yes (throttles) |
| C7 | `BaseAPIView` defaults to `AllowAny`, inverting the safe default | Medium | Yes (all views) |
| C8 | `CORS_ALLOWED_ORIGINS` defined twice; localhost default wins | Medium | Yes (prod env) |
| C9 | `print(SENTRY_DSN, ...)` leaks the DSN to stdout | Medium | No |
| C10 | `register_monitor` may never be called; duplicate Sentry events if it is | Medium | Yes |
| C11 | URL-level 404/500 and GraphQL bypass the contract | Medium | Yes |
| C12 | Family codes used by infrastructure errors are not in `ErrorCode` | Low | No |
| C13 | `set_rollback()` skipped for app errors | Low (latent) | Yes |
| C14 | `InfrastructureError` has no status whitelist | Low | No |
| C15 | `error_response()` always formats as validation | Low | No |
| C16 | `RequestIDMiddleware` weaknesses | Low | Yes |
| C17 | Minor items (see list) | Low | No |

---

## 3. Concerns in detail

### C1. Duplicate `ErrorCode` attribute with two different values  [HIGH]

**Claim.** In `apps/core/error_codes.py`, `SETTLEMENT_ALREADY_EXISTS` is assigned twice in the same class body:
- under "Logistics": `"settlement_already_exists"`
- under "Logistics / Settlement": `"settlement_exists"`

Python keeps the last assignment, so the API sends `settlement_exists`. The file's own rules say values are a public API that the frontend switches on. `COURIER_API_TIMEOUT` is also defined twice, with the same value, so that one is harmless. The whole file is also repeated as a commented-out block at the bottom.

**Verify.**
```bash
python manage.py shell -c "from apps.core.error_codes import ErrorCode as E; print(E.SETTLEMENT_ALREADY_EXISTS)"
# expected if confirmed: settlement_exists

grep -rn "settlement_already_exists\|settlement_exists\|SETTLEMENT_ALREADY_EXISTS" . \
  --include=*.py --include=*.ts --include=*.tsx --include=*.js --include=*.jsx --include=*.md
```
Report: which literal value the frontend, tests and docs expect, and which `raise` sites use the constant.

Also scan for any other duplicated names. A runtime check can't see them (the later one overwrites the earlier), so parse the source:
```python
import ast, collections
tree = ast.parse(open("apps/core/error_codes.py").read())
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ErrorCode")
names = [t.id for n in cls.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)]
print([k for k, v in collections.Counter(names).items() if v > 1])
```

**Suggested fix (don't apply).** Pick the canonical value based on what the frontend actually consumes, delete the other line, and add the AST check above as a unit test. Delete the commented-out duplicate block.

---

### C2. Same exception logged twice at ERROR  [HIGH]

**Claim.** In `custom_exception_handler`, branch 1 (`isinstance(exc, BaseAppError)`), when an error has both `internal` set and `notify=True`:
1. `logger.log(logging.ERROR, "... internal context ...", exc_info=exc.notify)` fires, then
2. `logger.error("%s: %s [code=...", ..., exc_info=True)` fires right after.

That is two ERROR records with tracebacks for one exception. It contradicts the module docstring's "one log entry per exception" policy, and with Sentry's default logging integration it likely means two Sentry events.

**Verify.** Write a throwaway test (don't commit it):
```python
import logging
from apps.core.api.exceptions import custom_exception_handler
from apps.core.exceptions import InternalServerError

def test_count_logs(caplog):
    exc = InternalServerError("boom", internal={"k": "v"})   # notify defaults True
    with caplog.at_level(logging.DEBUG, logger="apps.core.api.exceptions"):
        custom_exception_handler(exc, {"request": None})
    errs = [r for r in caplog.records if r.levelno >= logging.ERROR]
    print(len(errs), [(r.levelname, bool(r.exc_info)) for r in errs])
    # confirmed if this prints 2 entries, both ERROR with exc_info
```
Repeat with `internal=None` (expect 1) and with a `DomainError(... internal={...})` (expect DEBUG + WARNING, which is also two records but at different levels).

**Suggested fix (don't apply).** Emit one record per exception and attach `internal` to it via `extra={...}`, or log it only at DEBUG when `notify` is False.

---

### C3. `SensitiveDataFilter` does not protect secrets  [HIGH]

**Claim.** Five separate problems:

1. **It redacts the key name, not the value.** `re.sub(r'(?i)password', '[REDACTED]', "password=hunter2")` gives `[REDACTED]=hunter2`, so the secret survives.
2. **It mangles harmless text.** `token_expired` becomes `[REDACTED]_expired`, which corrupts error codes in logs. `Password reset sent` is also altered.
3. **It only edits `record.msg` (the template), never `record.args`.** The handler logs `exc.code` and `exc.internal` via `%s` arguments, so anything in `internal` passes through untouched.
4. **It ignores `extra={...}` fields.** `ExtraFieldsFormatter` prints every non-standard attribute (for example `errors=serializer.errors` from `validate_request_or_400`) after the filter has run.
5. **The card pattern only matches `dddd-dddd-dddd-dddd`.** Plain 16-digit numbers or space-separated groups are not caught.

Also a "what I couldn't see" item: whether the filter is attached to the **handlers** in `LOGGING`. A filter on a parent logger does not apply to records from child loggers, and many setups attach it to the wrong place.

**Verify.**
```python
import logging
from <module-containing-filter> import SensitiveDataFilter   # find the real path first
f = SensitiveDataFilter()

r1 = logging.LogRecord("t", logging.INFO, "", 0, "login password=hunter2 code=token_expired", None, None)
f.filter(r1); print(r1.getMessage())
# confirmed if: "login [REDACTED]=hunter2 code=[REDACTED]_expired"

r2 = logging.LogRecord("t", logging.INFO, "", 0, "ctx: %s", ({"password": "hunter2"},), None)
f.filter(r2); print(r2.getMessage())
# confirmed if hunter2 is still visible
```
Then open `config/logging.py` and report: is `SensitiveDataFilter` listed under `filters`, and does **every handler** that writes to console/file/Sentry list it in its own `filters`?

**Suggested fix (don't apply).** Redact by key and value (for example `password\s*[=:]\s*\S+`), process the fully formatted message (`record.getMessage()`) and scrub `record.__dict__` extras, attach the filter to handlers, and avoid matching bare words like `token`.

---

### C4. Top-level `errors.code` may collapse into the specific code  [MEDIUM, design question]

**Claim.** `_app_error_family()` returns the exception class's `default_code` unless it equals `"domain_error"`. The envelope docs say top-level `errors.code` is the broad **family** (`not_found`, `conflict_error`) and `non_fields.code` is the **specific cause**. But if a feature app defines a subclass like:
```python
class CouponExpiredError(ConflictError):
    default_code = ErrorCode.COUPON_EXPIRED
```
then top-level `errors.code` becomes `coupon_expired`, the same as `non_fields.code`, and the two-level design is lost. Also, a per-call `code=` override changes `non_fields.code` but never the top-level code.

This one I noticed while writing this brief. It was not in my first review.

**Verify.**
```bash
grep -rn "(DomainError)\|(ConflictError)\|(NotFoundError)\|(UnprocessableEntityError)\|(PermissionDeniedError)\|(AuthenticationRequiredError)\|(InfrastructureError)" apps --include=*.py
```
For each subclass, note what `default_code` is. Then:
```python
from apps.core.exceptions import ConflictError
from apps.core.api.exceptions import build_envelope_from_exception
from apps.core.error_codes import ErrorCode

class CouponExpiredError(ConflictError):
    default_code = ErrorCode.COUPON_EXPIRED

print(build_envelope_from_exception(CouponExpiredError()))
# confirmed if errors.code == "coupon_expired" == non_fields.code
```
Report whether real subclasses behave this way and whether the frontend relies on top-level `errors.code` being a family.

**Owner decision needed.** Should the family come from the class hierarchy (stable) while the specific code lives only in `non_fields.code`? The fix would be a separate `family` class attribute.

---

### C5. Nested serializer errors become `str(dict)`  [MEDIUM]

**Claim.** `_resolve_single(value)` handles a list by taking `value[0]` and passing it to `_extract_error_detail`, which only knows `ErrorDetail` and otherwise does `str(detail)`. For a nested serializer the value is a dict, and for `many=True` it is a list of dicts whose first element may be `{}`. The client receives a stringified dict (or the literal string `"{}"`) as the "message".

**Verify.**
```python
from rest_framework import serializers
from apps.core.api.exceptions import _format_drf_errors

class Inner(serializers.Serializer):
    qty = serializers.IntegerField()

class Outer(serializers.Serializer):
    item = Inner()
    items = Inner(many=True)

s = Outer(data={"item": {"qty": "x"}, "items": [{"qty": 1}, {"qty": "x"}]})
s.is_valid()
print(s.errors)
print(_format_drf_errors(s.errors, 400))
# confirmed if fields.item.message looks like "{'qty': [ErrorDetail(...)]}"
# and fields.items.message == "{}"
```
Also grep for nested serializers actually used in write endpoints (cart items, order lines, addresses).

**Suggested fix (don't apply).** Flatten recursively into dotted paths (`item.qty`, `items.1.qty`), or document and test a nested shape.

---

### C6. `rateLimit` meta missing on raised app errors  [MEDIUM]

**Claim.** In `custom_exception_handler`, branch 1 (app errors) and branch 3 (unhandled) call `_build_response(...)` **without** `request=request`, so `meta.rateLimit` is never included. Branch 2 passes `request=request`. Errors returned via `BaseAPIView.app_error_response()` do get it, through `transform_payload`. So the same error shows different `meta` depending on whether it was raised or returned. Separately, the rateLimit/datetime block is duplicated in `_build_response` and `transform_payload`.

**Verify.**
1. Open `apps/core/throttles.py`. Where and on which object (DRF `Request` or `HttpRequest`) is `_rate_limit_info` set?
2. Test:
```python
import types
from apps.core.api.exceptions import custom_exception_handler
from apps.core.exceptions import NotFoundError

req = types.SimpleNamespace(id="r1", _rate_limit_info={"limit": 10, "remaining": 3, "reset_at": 1700000000})
resp = custom_exception_handler(NotFoundError(), {"request": req})
print(resp.data["meta"])
# confirmed if only {"request_id": "r1"}: no rateLimit
```

**Suggested fix (don't apply).** One helper `build_rate_limit_meta(request)` used by both places, and pass `request=request` in all branches.

---

### C7. `BaseAPIView` defaults to `AllowAny`  [MEDIUM]

**Claim.** `settings.py` sets `DEFAULT_PERMISSION_CLASSES = IsAuthenticated`, but `BaseAPIView` overrides it with `permission_classes = [AllowAny]`. Any view inheriting it without its own override is public. The secure default is inverted.

**Verify.**
```bash
grep -rn "BaseAPIView" apps --include=*.py
```
For every subclass, report whether it sets `permission_classes` explicitly. List any that inherit `AllowAny` implicitly and expose non-public data or actions. Confirm with a test that an unauthenticated request to one such endpoint returns 2xx.

**Suggested fix (don't apply).** Remove the override so the settings default applies, and put `AllowAny` explicitly on the public views.

---

### C8. `CORS_ALLOWED_ORIGINS` defined twice  [MEDIUM]

**Claim.** `settings.py` defines it at the top (`default=[]`) and again in the "CORS" section (`default=['https://localhost:5173']`). The second wins, so if the env var is missing in production, localhost is an allowed origin (with `CORS_ALLOW_CREDENTIALS` possibly true).

**Verify.**
```bash
grep -n "CORS_ALLOWED_ORIGINS" config/settings*.py
# then, with the env var unset:
env -u CORS_ALLOWED_ORIGINS python manage.py shell -c "from django.conf import settings; print(settings.CORS_ALLOWED_ORIGINS, settings.CORS_ALLOW_CREDENTIALS)"
```
Report whether production env files set the variable explicitly. This decides whether the issue is real or only a latent footgun.

---

### C9. DSN printed to stdout  [MEDIUM]

**Claim.** Inside `if SENTRY_DSN:`, `print(SENTRY_DSN, env('SENTRY_ENVIRONMENT', ...))` writes the DSN into container and CI logs.

**Verify.** `grep -n "print(" config/settings*.py`. Report the line.
**Suggested fix (don't apply).** Remove it, or log only the environment name.

---

### C10. `register_monitor` never called, and Sentry duplication risk  [MEDIUM]

**Claim.**
- `register_monitor()` is defined, but I saw no call site. If nothing registers Sentry, `notify=True` only produces a log line.
- `sentry_sdk.init(...)` is configured with default integrations, including logging. By default, `logger.error(...)` becomes a Sentry event. So Sentry may already be receiving these events through the log records, and registering Sentry as a monitor would send a second event per error.

**Verify.**
```bash
grep -rn "register_monitor" . --include=*.py
```
Check every `AppConfig.ready()`. Then report: is anything registered? If so, does it call `sentry_sdk.capture_exception`? With both paths active, would one exception produce two events?

---

### C11. URL-level 404/500 and GraphQL bypass the contract  [MEDIUM]

**Claim.**
1. If `config/urls.py` has no `handler404` / `handler500`, requests to unknown URLs (and 500s raised outside DRF views, such as in middleware) return Django's HTML page, not the JSON envelope. Note that `DEFAULT_RENDERER_CLASSES` only governs DRF views.
2. `graphene_django` is installed and `GRAPHENE["SCHEMA"]` is set. Graphene formats its own `errors`, so GraphQL clients see a different error shape and none of the logging/monitoring policy applies.

**Verify.**
```bash
grep -n "handler404\|handler500\|graphql\|GraphQL" config/urls.py
# with DEBUG=False:
curl -i http://localhost:8000/api/does-not-exist/
```
Report the response `Content-Type` and body. For GraphQL, send a failing query and report the error shape. Say whether GraphQL is in scope for this contract.

---

### C12. Infrastructure family codes are outside `ErrorCode`  [LOW]

**Claim.** `core/exceptions.py` declares `default_code` values `infrastructure_error`, `internal_server_error`, `bad_gateway_error`, `gateway_timeout_error`, and `app_error` (for the base). None exist in `ErrorCode`, yet `_app_error_family()` returns them as the top-level `errors.code`. Meanwhile a DRF-raised 500 resolves to `server_error`, so the same kind of failure gets two different top-level codes depending on how it was raised. The `ErrorCode` docstring says every code must be defined there.

**Verify.**
```bash
python manage.py shell -c "
from apps.core.error_codes import ErrorCode as E
vals = {v for k, v in vars(E).items() if not k.startswith('_')}
for c in ['infrastructure_error','internal_server_error','bad_gateway_error','gateway_timeout_error','app_error']:
    print(c, c in vals)"
```

---

### C13. `set_rollback()` skipped for app errors  [LOW, latent]

**Claim.** DRF's `exception_handler` calls `set_rollback()`. Branch 1 (app errors) and branch 3 (unhandled) never call it. This only matters if `ATOMIC_REQUESTS` is enabled, which it is not in the `settings.py` I saw.

**Verify.** `grep -rn "ATOMIC_REQUESTS" config/`. Also check whether views wrap writes in `transaction.atomic()` themselves; an exception leaving that block rolls back naturally, so that case is safe.

---

### C14. `InfrastructureError` has no status whitelist  [LOW]

**Claim.** `DomainError` validates `status_code` against `ALLOWED_STATUS_CODES`. `InfrastructureError.__init__` computes `status` but never validates it, so `InfrastructureError(status_code=400)` is accepted and still has `notify=True`.

**Verify.** `python manage.py shell -c "from apps.core.exceptions import InfrastructureError as I; print(I(status_code=400).status_code)"` should print `400` if confirmed.

---

### C15. `error_response()` always formats as validation  [LOW, possibly by design]

**Claim.** `BaseAPIView.error_response()` calls `_format_drf_errors(errors, status_code)` with the default `category="validation"`, so `errors.code` is always `validation_error`, even if a caller passes `status_code=404`. The docstring of `_format_drf_errors` says this default is intentional for serializer errors.

**Verify.** `grep -rn "error_response(" apps --include=*.py` and list callers that pass a non-400 status or a non-serializer `errors` value. If there are none, mark `REFUTED (by design, no misuse)`.

---

### C16. `RequestIDMiddleware` weaknesses  [LOW]

**Claim.**
1. It always generates a new UUID and ignores an inbound `X-Request-ID` from a proxy or gateway, which breaks trace correlation.
2. Nothing attaches `request_id` to log records automatically; it appears only where code passes `extra={"request_id": ...}`, so Django, Celery and third-party logs don't carry it.
3. `CorsMiddleware` runs first in `MIDDLEWARE` and answers preflight requests itself, so those responses get no `X-Request-ID` header.

**Verify.** Send `curl -i -H "X-Request-ID: abc" /api/...` and check the response header. Check `LOGGING` for a filter that injects `request_id`. Send an `OPTIONS` preflight and check for the header.

---

### C17. Minor items (verify quickly; each one is a one-line report)

| Item | Where | Check |
|------|-------|-------|
| `included` added after `Response(...)` is built and after `transform_payload` | `mixins.py` → `build_response` | Works only because the payload dict is shared; it skips `transform_payload` |
| Private name imported across modules | `views.py`: `from .exceptions import ..., _format_drf_errors` | Consider making it public |
| `_exception_message`: `getattr(exc, "status_code", 500)` defaults to 500 for Django's `Http404` / `PermissionDenied`, so the `response_data["detail"]` fallback is unreachable for them | `api/exceptions.py` | Output is still fine (status summary used) |
| `ExtraFieldsFormatter` appends extras after the traceback block | formatter file | Log parsers may mis-split |
| `traces_sample_rate=1.0` | `settings.py` Sentry block | Cost and noise in production |
| `'apps.recomendations'` looks like a typo | `PROJECT_APPS` | Compare with the real directory name |
| Two comments numbered "1." in `MIDDLEWARE` | `settings.py` | Cosmetic |
| Exception `message` is public | everywhere `raise ...(message=...)` | `grep -rn "message=str(" apps` to find places passing `str(e)` |

---

## 4. Rules for your investigation

- Do not edit source files. Throwaway tests are fine, but don't commit them.
- Run existing tests before and after your throwaway tests, and say whether any were already failing.
- If a concern is `REFUTED`, say precisely what in the code disproves it so I can learn from it.
- If you find something I missed in the same files, add it under "Additional findings".

---

## 5. Report back in this format

| ID | Verdict | Evidence (file:function, output) | Notes / conditions |
|----|---------|----------------------------------|--------------------|
| C1 | | | |
| C2 | | | |
| C3 | | | |
| C4 | | | |
| C5 | | | |
| C6 | | | |
| C7 | | | |
| C8 | | | |
| C9 | | | |
| C10 | | | |
| C11 | | | |
| C12 | | | |
| C13 | | | |
| C14 | | | |
| C15 | | | |
| C16 | | | |
| C17 | | | |

**Additional findings:** (anything new)

**Questions for the owner:** (design decisions such as C4 and C7, and whether GraphQL is in scope)