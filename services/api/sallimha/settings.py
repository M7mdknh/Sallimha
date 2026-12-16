"""Sallimha settings.

Environment-driven. `SALLIMHA_ENV` is one of local | test | staging | production.
Local and test environments get clearly-labelled development keys when none are
supplied; staging and production refuse to start without real secrets.
"""

import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent.parent


def _read_env_file(path: Path) -> dict[str, str]:
    """`NAME=value` lines of a local .env (comments, blank lines, `export`, spaces and matching quotes allowed)."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    values = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = (part.strip() for part in line.split("=", 1))
        name = name.removeprefix("export ").strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[name] = value
    return values


# Local development reads the git-ignored .env (scripts/init_local_env.py creates it). Real environment variables
# always win; staging and production never read a file (their values come from the host's secret store), and the
# test runner never does, so a developer's .env cannot change test results.
_LOCAL_FILE = {} if "pytest" in sys.modules else _read_env_file(
    Path(os.environ.get("SALLIMHA_ENV_FILE") or REPO_ROOT / ".env"))
if (os.environ.get("SALLIMHA_ENV") or _LOCAL_FILE.get("SALLIMHA_ENV")) == "local":
    for _name, _value in _LOCAL_FILE.items():
        os.environ.setdefault(_name, _value)

# Must be named explicitly: an unset value used to fall back to "local", which would quietly enable the
# simulator, the fake transport and the development secrets on a misconfigured server. The test runner is the
# one exception (it always runs as "test").
ENVIRONMENTS = {"local", "test", "staging", "production"}
ENVIRONMENT = os.environ.get("SALLIMHA_ENV") or ("test" if "pytest" in sys.modules else "")
if ENVIRONMENT not in ENVIRONMENTS:
    raise ImproperlyConfigured("SALLIMHA_ENV must be one of local, test, staging or production")
IS_DEV = ENVIRONMENT in {"local", "test"}


def _env(name: str, default: str) -> str:
    """An optional setting. `NAME=` with nothing after it (common in .env files and secret stores) means the
    default, never an empty path, an empty choice or a crash."""
    return os.environ.get(name, "").strip() or default


def _directory(name: str, default: Path) -> Path:
    """An optional directory; a relative value is relative to the repository root, not to whichever directory the
    process happens to start in."""
    path = Path(_env(name, str(default)))
    return path if path.is_absolute() else REPO_ROOT / path


def _whole(name: str, default: str) -> int:
    raw = _env(name, default)
    if not raw.isdigit():
        raise ImproperlyConfigured(f"{name} must be a whole number (0 or more), not {raw!r}")
    return int(raw)


DEV_ONLY_VALUES: dict[str, str] = {}  # the public development defaults below, by setting name


def _secret(name: str, dev_default: str) -> str:
    DEV_ONLY_VALUES[name] = dev_default
    value = os.environ.get(name, "")
    if value and value == dev_default and not IS_DEV:
        raise ImproperlyConfigured(f"{name} is the development value from the source code; set a real secret "
                                   "(see .env.example for how to generate one)")
    if value:
        return value
    if IS_DEV:
        return dev_default
    raise ImproperlyConfigured(f"{name} must be set outside local/test environments")


def _list(name: str, dev_default: str) -> list[str]:
    """A comma-separated setting. Outside local/test it must be set explicitly: a localhost default on a server
    makes every request fail with 400 and nothing says why."""
    raw = os.environ.get(name, "") or (dev_default if IS_DEV else "")
    values = [v.strip() for v in raw.split(",") if v.strip()]
    if not values:
        raise ImproperlyConfigured(f"{name} must be set outside local/test environments (comma-separated)")
    return values


def _at_least(name: str, value: str, minimum: int) -> str:
    if not IS_DEV and len(value) < minimum:
        raise ImproperlyConfigured(f"{name} must be at least {minimum} characters outside local/test environments")
    return value


def _fernet_keys(name: str, keys: list[str]) -> list[str]:
    from cryptography.fernet import Fernet

    for key in keys:
        try:
            Fernet(key)
        except (ValueError, TypeError) as exc:
            raise ImproperlyConfigured(
                f"{name} must be a Fernet key (32 bytes, urlsafe base64): generate one with "
                "python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"") from exc
    return keys


SECRET_KEY = _at_least("DJANGO_SECRET_KEY",
                       _secret("DJANGO_SECRET_KEY", "dev-only-insecure-secret-key-not-for-staging-or-production"), 50)
# Rotation without signing everyone out: move the old key here, remove it once sessions have turned over.
SECRET_KEY_FALLBACKS = [k for k in os.environ.get("DJANGO_SECRET_KEY_FALLBACKS", "").split(",") if k]
DEBUG = os.environ.get("DJANGO_DEBUG", "1" if IS_DEV else "0") == "1"
if DEBUG and not IS_DEV:
    raise ImproperlyConfigured("DJANGO_DEBUG=1 is only allowed in local/test environments: debug pages expose settings")
ALLOWED_HOSTS = _list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = _list("DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost:5180,http://127.0.0.1:5180")
if not IS_DEV and any(not o.startswith("https://") for o in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("DJANGO_CSRF_TRUSTED_ORIGINS must list https:// origins outside local/test")

# Fernet key (urlsafe base64, 32 bytes) for field encryption; HMAC key for keyed hashes.
FIELD_ENCRYPTION_KEY = _fernet_keys(
    "FIELD_ENCRYPTION_KEY", [_secret("FIELD_ENCRYPTION_KEY", "ZGV2LW9ubHktZmllbGQta2V5LTMyLWJ5dGVzLWxvbmc=")])[0]
HASH_KEY = _at_least("HASH_KEY", _secret("HASH_KEY", "dev-only-hash-key"), 32)
# Key rotation (ADR-0009, docs/runbooks/secret-rotation.md): previous keys keep old data readable and findable
# until `manage.py rotate_keys --verify` reports nothing pending.
FIELD_ENCRYPTION_KEYS_PREVIOUS = _fernet_keys(
    "FIELD_ENCRYPTION_KEYS_PREVIOUS", [k for k in os.environ.get("FIELD_ENCRYPTION_KEYS_PREVIOUS", "").split(",") if k])
HASH_KEY_PREVIOUS = os.environ.get("HASH_KEY_PREVIOUS", "")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "rest_framework",
    "drf_spectacular",
    "core",
    "ops",
    "messaging",
    "console",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.CorrelationIdMiddleware",
    "core.middleware.ServiceUnavailableMiddleware",
    "core.middleware.RunWorkerAfterRequest",
]

ROOT_URLCONF = "sallimha.urls"
WSGI_APPLICATION = "sallimha.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]


def _database_from_url(url: str) -> dict:
    parsed = urlparse(url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ImproperlyConfigured("DATABASE_URL must be a PostgreSQL URL")
    # Query parameters are libpq options (sslmode, sslrootcert, connect_timeout, …), passed to the driver as given.
    options = dict(parse_qsl(parsed.query, keep_blank_values=False))
    if IS_DEV:
        # Local/test only: tests and the demo reset empty every table, the audit table included (core migration 0008).
        options["options"] = f"{options.get('options', '')} -c sallimha.allow_truncate=on".strip()
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": parsed.path.lstrip("/"),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or 5432),
        "CONN_MAX_AGE": 0,
        "ATOMIC_REQUESTS": False,
        "OPTIONS": options,
    }


_DATABASE_URL = os.environ.get("DATABASE_URL") or (
    "postgres://sallimha:sallimha-local-only@127.0.0.1:55432/sallimha" if IS_DEV else "")
if not _DATABASE_URL:
    raise ImproperlyConfigured("DATABASE_URL must be set outside local/test environments (postgres://user:pass@host/db)")
DATABASES = {"default": _database_from_url(_DATABASE_URL)}
# A transaction-mode pooler (Neon's pooled URL, PgBouncer) cannot keep a server-side cursor between transactions
# (Django 6.1 docs). Django uses client-side binding with psycopg 3, so no prepared statements reach the pooler, and the
# advisory locks are transaction-level (core.locks).
if _env("DATABASE_POOLED", "0") == "1":
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "ar"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DISPLAY_TIME_ZONE = "Asia/Riyadh"

STATIC_URL = "static/"
# The built console (apps/web/dist; /app/console in the image) is served from the same origin as the API.


def _console_dist_default(api_dir: Path, repo_root: Path) -> Path:
    """Vercel deploys services/api only (ADR-0017); its build step copies the console into services/api/console_dist.
    Everywhere else the console is apps/web/dist, or CONSOLE_DIST (the image sets /app/console)."""
    inside = api_dir / "console_dist"
    return inside if inside.is_dir() else repo_root / "apps" / "web" / "dist"


CONSOLE_DIST = _directory("CONSOLE_DIST", _console_dist_default(BASE_DIR, REPO_ROOT))
WHITENOISE_ROOT = str(CONSOLE_DIST) if CONSOLE_DIST.is_dir() else None
MEDIA_ROOT_PRIVATE = _directory("MEDIA_ROOT_PRIVATE", REPO_ROOT / "var" / "media")
# Private evidence storage: "local" (development) or "s3" (any S3-compatible private bucket; credentials come from
# the standard AWS_* variables or the platform's workload identity, never from source).
MEDIA_STORAGE = _env("MEDIA_STORAGE", "local")
MEDIA_S3_BUCKET = os.environ.get("MEDIA_S3_BUCKET", "")
MEDIA_S3_REGION = os.environ.get("MEDIA_S3_REGION", "")
MEDIA_S3_ENDPOINT_URL = os.environ.get("MEDIA_S3_ENDPOINT_URL", "")
# Unset: AES256. Empty or "none" only for a provider that rejects the header (it then sends none).
MEDIA_S3_SSE = os.environ.get("MEDIA_S3_SSE", "AES256").strip()
if MEDIA_S3_SSE.lower() == "none":
    MEDIA_S3_SSE = ""
# The bucket's own key (ADR-0017). Empty: the standard AWS_* variables or workload identity. Needed where another
# service already uses AWS_ACCESS_KEY_ID (Vercel's Neon integration); never logged.
MEDIA_S3_ACCESS_KEY_ID = os.environ.get("MEDIA_S3_ACCESS_KEY_ID", "")
MEDIA_S3_SECRET_ACCESS_KEY = os.environ.get("MEDIA_S3_SECRET_ACCESS_KEY", "")
if bool(MEDIA_S3_ACCESS_KEY_ID) != bool(MEDIA_S3_SECRET_ACCESS_KEY):
    raise ImproperlyConfigured("Set both MEDIA_S3_ACCESS_KEY_ID and MEDIA_S3_SECRET_ACCESS_KEY, or neither")
# path | virtual | auto; defaults to path for custom (non-AWS) endpoints such as Oracle's S3-compatible API.
MEDIA_S3_ADDRESSING_STYLE = os.environ.get("MEDIA_S3_ADDRESSING_STYLE", "")
if MEDIA_STORAGE not in {"local", "s3"} or (MEDIA_STORAGE == "s3" and not MEDIA_S3_BUCKET):
    raise ImproperlyConfigured("MEDIA_STORAGE must be local or s3 (with MEDIA_S3_BUCKET)")
MEDIA_MAX_BYTES = 10 * 1024 * 1024
# Uploads larger than this stream to a temporary file instead of memory; the request body as a whole is capped too.
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
MEDIA_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not IS_DEV
CSRF_COOKIE_SECURE = not IS_DEV
SESSION_COOKIE_AGE = 12 * 60 * 60
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
# HTTPS outside local/test. Health probes may arrive over plain HTTP from the platform's load balancer.
SECURE_SSL_REDIRECT = not IS_DEV
SECURE_REDIRECT_EXEMPT = [r"^healthz$", r"^readyz$"]
# Start small on staging; raise (e.g. 31536000) only once HTTPS is confirmed for the whole domain.
SECURE_HSTS_SECONDS = 0 if IS_DEV else _whole("SECURE_HSTS_SECONDS", "3600")
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.environ.get("SECURE_HSTS_INCLUDE_SUBDOMAINS", "0") == "1"
SECURE_HSTS_PRELOAD = os.environ.get("SECURE_HSTS_PRELOAD", "0") == "1"
# Cross-site requests carry the origin only (never the path, which holds ticket ids): a website-restricted Google
# Maps browser key is checked against it (ADR-0013). Same-site requests keep the full referrer.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["console.auth.CsrfSessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "console.exceptions.handler",
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Sallimha console API",
    "VERSION": "0.1.0",
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "TicketStateEnum": "console.serializers.TICKET_STATES",
        "RequestStateEnum": "console.serializers.REQUEST_STATES",
        "ContactStateEnum": "console.serializers.CONTACT_STATES",
        "EventStatusEnum": "console.serializers.EVENT_STATUSES",
        "TeamStatusEnum": "console.serializers.TEAM_STATUSES",
        "WorkStatusEnum": "console.serializers.WORK_STATUSES",
        "IncidentStatusEnum": "console.serializers.INCIDENT_STATUSES",
        "RoleEnum": "console.serializers.ROLES",
        "CarryoverStatusEnum": "console.serializers.CARRYOVER_STATUSES",
        "WhatsAppStatusEnum": "console.serializers.WHATSAPP_STATUSES",
        "OutboxAttentionStatusEnum": "console.serializers.OUTBOX_ATTENTION_STATUSES",
        "MessageStatusEnum": "console.serializers.MESSAGE_STATUSES",
        "PinSourceEnum": "console.serializers.PIN_SOURCES",
        "LanguageEnum": "console.serializers.LANGUAGES",
        "HandoverMethodEnum": "console.serializers.HANDOVER_METHODS",
        "ReleaseMethodEnum": "console.serializers.RELEASE_METHODS",
        "EventTypeEnum": "console.serializers.EVENT_TYPES",
        "CarsRangeEnum": "console.serializers.CAR_RANGES",
    },
}

# WhatsApp transport. "fake" is the local simulator; its results are SIMULATED.
WHATSAPP_TRANSPORT = _env("WHATSAPP_TRANSPORT", "fake" if IS_DEV else "cloud")
if WHATSAPP_TRANSPORT not in {"cloud", "fake"}:
    raise ImproperlyConfigured("WHATSAPP_TRANSPORT must be cloud (or fake in local/test environments)")
WHATSAPP_APP_SECRET = _secret("WHATSAPP_APP_SECRET", "dev-only-simulator-app-secret")
WHATSAPP_APP_SECRET_PREVIOUS = os.environ.get("WHATSAPP_APP_SECRET_PREVIOUS", "")
WHATSAPP_ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID", "")
# The number customers write to (front desk link and QR, ADR-0020), e.g. +966551989418. Public by design.
WHATSAPP_DISPLAY_NUMBER = re.sub(r"[\s\-()]", "", os.environ.get("WHATSAPP_DISPLAY_NUMBER", ""))
if WHATSAPP_DISPLAY_NUMBER and not re.fullmatch(r"\+\d{8,15}", WHATSAPP_DISPLAY_NUMBER):
    raise ImproperlyConfigured("WHATSAPP_DISPLAY_NUMBER must be an international number, e.g. +966551989418")
WHATSAPP_VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "")
# The booking form published in WhatsApp Manager → Flows (infra/whatsapp/booking-flow.json; ADR-0020 amendment). Empty:
# the front desk asks the booking questions one by one in the chat instead.
WHATSAPP_BOOKING_FLOW_ID = os.environ.get("WHATSAPP_BOOKING_FLOW_ID", "").strip()
if WHATSAPP_BOOKING_FLOW_ID and not WHATSAPP_BOOKING_FLOW_ID.isdigit():
    raise ImproperlyConfigured("WHATSAPP_BOOKING_FLOW_ID must be the numeric Flow ID shown in WhatsApp Manager")
# The optional rating form after a customer-service conversation ends (infra/whatsapp/rating-flow.json). Without it the
# customer rates with three buttons and no note.
WHATSAPP_RATING_FLOW_ID = os.environ.get("WHATSAPP_RATING_FLOW_ID", "").strip()
# The booking form version whose end list has "next morning" times (infra/whatsapp/booking-flow.json, 2026-12-16). Turn
# on together with WHATSAPP_BOOKING_FLOW_ID of that version: an older form does not declare the list and may not open.
WHATSAPP_BOOKING_FLOW_NEXT_DAY = os.environ.get("WHATSAPP_BOOKING_FLOW_NEXT_DAY", "").strip().lower() in {
    "1", "true", "on", "yes"}
if WHATSAPP_RATING_FLOW_ID and not WHATSAPP_RATING_FLOW_ID.isdigit():
    raise ImproperlyConfigured("WHATSAPP_RATING_FLOW_ID must be the numeric Flow ID shown in WhatsApp Manager")
# Staff work in the web app; customers use WhatsApp (ADR-0011). "whatsapp" keeps the retired valet conversation for
# its tests only (decision V1): never in staging or production.
# The site's public address: the valets' WhatsApp alerts link to its /work page (ADR-0028). Must match the URL in the
# approved `valet_request_alert` template's button.
PUBLIC_APP_URL = os.environ.get("PUBLIC_APP_URL", "https://www.sallimhom.app").strip()
# ADR-0028: the valets' new-request alerts start only when this is on, after Meta has approved the
# valet_request_alert template (before that, each alert outside a valet's 24-hour window would fail at Meta).
VALET_WHATSAPP_ALERTS = os.environ.get("VALET_WHATSAPP_ALERTS", "").strip().lower() in {"1", "true", "on", "yes"}
# ADR-0031: the "car waiting to be parked" alert has its own templates (valet_park_alert / _ar), so its own switch: on
# only once both are Active, or every supervisor registration would queue refused messages.
VALET_PARK_ALERTS = os.environ.get("VALET_PARK_ALERTS", "").strip().lower() in {"1", "true", "on", "yes"}
STAFF_CHANNEL = _env("STAFF_CHANNEL", "app")
if STAFF_CHANNEL not in {"app", "whatsapp"}:
    raise ImproperlyConfigured("STAFF_CHANNEL must be app or whatsapp")
if STAFF_CHANNEL == "whatsapp" and not IS_DEV:
    raise ImproperlyConfigured("STAFF_CHANNEL=whatsapp (the retired valet WhatsApp flow, ADR-0011) is only allowed in "
                               "local/test environments; staff use the app")
# Parking map (ADR-0013): a browser key restricted to the staff app's sites and the Maps JavaScript API, and a Map ID
# for advanced markers. Unset by default: the app then shows "map not configured" and keeps the text location.
GOOGLE_MAPS_BROWSER_KEY = os.environ.get("GOOGLE_MAPS_BROWSER_KEY", "").strip()
GOOGLE_MAPS_MAP_ID = os.environ.get("GOOGLE_MAPS_MAP_ID", "").strip()

SIMULATOR_ENABLED = os.environ.get("SIMULATOR_ENABLED", "1" if IS_DEV else "0") == "1"
if SIMULATOR_ENABLED and not IS_DEV:
    raise ImproperlyConfigured("SIMULATOR_ENABLED is only allowed in local/test environments")
if WHATSAPP_TRANSPORT == "fake" and not IS_DEV:
    raise ImproperlyConfigured("WHATSAPP_TRANSPORT=fake is only allowed in local/test environments")
# Production serves real customers: the WhatsApp sender must be complete before it starts. Staging may run with
# WhatsApp BLOCKED (deploy_check reports it and stops a release unless --allow-blocked).
_MISSING_SENDER = [name for name in ("WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_VERIFY_TOKEN")
                   if not globals()[name]]
if ENVIRONMENT == "production" and _MISSING_SENDER:
    raise ImproperlyConfigured(f"Production needs the WhatsApp sender: set {', '.join(_MISSING_SENDER)}")

# A pass sends for at most messaging.outbox.SEND_BUDGET_S plus one in-flight send, so a working worker beats well
# inside this; below it, a slow provider made /readyz report a working worker as stale (B05-06). With a per-minute
# tick (WORKER_MODE=request) set it above the tick interval, e.g. 150.
WORKER_HEARTBEAT_STALE_SECONDS = _whole("WORKER_HEARTBEAT_STALE_SECONDS", "60")
# process: the long-running `manage.py run_worker` (ADR-0002). request: no long-running process (Vercel, ADR-0017);
# a request that queued work runs one pass, and a Cron Trigger calls /internal/worker-tick every minute.
WORKER_MODE = _env("WORKER_MODE", "process")
if WORKER_MODE not in {"process", "request"}:
    raise ImproperlyConfigured("WORKER_MODE must be process or request")
# Shared with the Cloudflare Cron Trigger. Empty: /internal/worker-tick answers 404.
WORKER_TICK_SECRET = os.environ.get("WORKER_TICK_SECRET", "")
if WORKER_MODE == "request" and not IS_DEV and not WORKER_TICK_SECRET:
    raise ImproperlyConfigured("WORKER_MODE=request needs WORKER_TICK_SECRET outside local/test (the per-minute tick)")
if WORKER_TICK_SECRET:
    _at_least("WORKER_TICK_SECRET", WORKER_TICK_SECRET, 32)
# The git revision the image was built from (Dockerfile build argument), shown by /healthz for the smoke test.
RELEASE = (_env("SALLIMHA_RELEASE", "") or _env("VERCEL_GIT_COMMIT_SHA", "") or "unknown")[:64]  # Vercel: ADR-0017
# How long a message that keeps failing transiently (provider outage) stays queued before it becomes a dead letter.
OUTBOX_TRANSIENT_RETRY_WINDOW_S = _whole("OUTBOX_TRANSIENT_RETRY_WINDOW_S", str(6 * 60 * 60))
# Number of trusted reverse proxies appending X-Forwarded-For. Must be explicit outside local/test: a wrong
# value makes every client look like the proxy and breaks login throttling (Security Guidance, HIGH).
if not _env("TRUSTED_PROXY_COUNT", "") and not IS_DEV:  # empty is not an explicit choice
    raise ImproperlyConfigured("TRUSTED_PROXY_COUNT must be set explicitly outside local/test (0 = no proxy)")
TRUSTED_PROXY_COUNT = _whole("TRUSTED_PROXY_COUNT", "0")
# Behind TLS-terminating proxies, trust their scheme header (only they can set it: the proxy overwrites it).
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if TRUSTED_PROXY_COUNT > 0 else None
# Preload and subdomain HSTS are domain-owner decisions (docs/decisions-needed.md), not defaults.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"mask": {"()": "core.logging.MaskingFilter"}},
    "formatters": {
        "plain": {
            "()": "core.logging.MaskingFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        }
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "filters": ["mask"], "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": _env("LOG_LEVEL", "INFO").upper()},
}
