"""Every refusal has a stable `code` (the contract's ErrorResponse; B04-03). DRF's own refusals (authentication,
permissions, CSRF, the 428 for a missing Idempotency-Key) otherwise carry only a `detail` text, which the app cannot
act on. Domain refusals already carry their code; field-level validation bodies are left as they are."""

from rest_framework.views import exception_handler

_RENAMED = {"not_authenticated": "not_signed_in", "permission_denied": "not_permitted"}


def handler(exc, context):
    response = exception_handler(exc, context)
    if response is None or not isinstance(response.data, dict) or set(response.data) != {"detail"}:
        return response
    codes = exc.get_codes() if hasattr(exc, "get_codes") else "generic"
    code = codes if isinstance(codes, str) else "generic"
    if response.status_code == 404:
        code = "not_found"  # Django's Http404 reaches here unconverted (B13-02)
    if code == "permission_denied" and str(response.data["detail"]).startswith("CSRF Failed"):
        code = "csrf_failed"
    response.data = {"code": _RENAMED.get(code, code), "detail": response.data["detail"]}
    return response
