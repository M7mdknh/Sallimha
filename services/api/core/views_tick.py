"""Per-minute worker pass for hosting without a long-running process (ADR-0017). A Cloudflare Cron Trigger calls it
with the shared secret. Absent (404) unless WORKER_TICK_SECRET is set."""

import hmac

from django.conf import settings
from django.http import Http404, HttpResponseForbidden, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core import wake


@csrf_exempt
@require_POST
def worker_tick(request):
    secret = settings.WORKER_TICK_SECRET
    if not secret:
        raise Http404
    supplied = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if not supplied or not hmac.compare_digest(supplied.encode(), secret.encode()):
        return HttpResponseForbidden()
    stats = wake.run_passes("cron")
    failing = [name for name, result in stats.items() if result == "error"]
    return JsonResponse({"ok": not failing, "failing": failing})
