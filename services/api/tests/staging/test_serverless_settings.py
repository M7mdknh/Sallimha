"""Settings for hosting without a long-running worker (ADR-0017). Placeholder values only, no secrets."""

import os
import subprocess
import sys

from tests.staging.test_deploy_settings import STAGING

TICK = "placeholder-tick-secret-0123456789abcdef"


def _settings(expr: str, **env) -> subprocess.CompletedProcess:
    code = f"import django; django.setup(); from django.conf import settings as s; print({expr})"
    base = {k: v for k, v in os.environ.items() if not k.startswith(("SIMULATOR", "WHATSAPP", "SALLIMHA", "DJANGO",
                                                                      "WORKER", "DATABASE"))}
    return subprocess.run([sys.executable, "-c", code], env={**base, **STAGING, **env}, capture_output=True, text=True,
                          check=False)


def test_the_default_is_the_long_running_worker():
    result = _settings("s.WORKER_MODE, repr(s.WORKER_TICK_SECRET), s.WORKER_HEARTBEAT_STALE_SECONDS")
    assert result.stdout.split() == ["process", "''", "60"], result.stderr


def test_request_mode_needs_a_tick_secret_outside_local():
    result = _settings("s.WORKER_MODE", WORKER_MODE="request")
    assert result.returncode != 0 and "WORKER_TICK_SECRET" in result.stderr


def test_a_short_tick_secret_is_refused():
    result = _settings("s.WORKER_MODE", WORKER_MODE="request", WORKER_TICK_SECRET="short")
    assert result.returncode != 0 and "WORKER_TICK_SECRET must be at least 32" in result.stderr


def test_an_unknown_worker_mode_is_refused():
    result = _settings("s.WORKER_MODE", WORKER_MODE="cron")
    assert result.returncode != 0 and "WORKER_MODE must be process or request" in result.stderr


def test_request_mode_with_a_secret_and_a_wider_heartbeat_window():
    result = _settings("s.WORKER_MODE, s.WORKER_HEARTBEAT_STALE_SECONDS", WORKER_MODE="request",
                       WORKER_TICK_SECRET=TICK, WORKER_HEARTBEAT_STALE_SECONDS="150")
    assert result.stdout.split() == ["request", "150"], result.stderr


def test_a_pooled_database_disables_server_side_cursors():
    expr = "s.DATABASES['default'].get('DISABLE_SERVER_SIDE_CURSORS', False)"
    assert _settings(expr).stdout.strip() == "False"
    pooled = _settings(expr, DATABASE_POOLED="1")
    assert pooled.stdout.strip() == "True", pooled.stderr


def test_the_console_built_inside_the_api_folder_is_preferred(tmp_path):
    # Vercel deploys services/api only; its build step copies the console to services/api/console_dist.
    from sallimha.settings import _console_dist_default

    api, repo = tmp_path / "repo" / "services" / "api", tmp_path / "repo"
    api.mkdir(parents=True)
    assert _console_dist_default(api, repo) == repo / "apps" / "web" / "dist"
    (api / "console_dist").mkdir()
    assert _console_dist_default(api, repo) == api / "console_dist"


def test_vercel_reports_the_deployed_commit_as_the_release():
    assert _settings("s.RELEASE", VERCEL_GIT_COMMIT_SHA="abc123").stdout.strip() == "abc123"
    image = _settings("s.RELEASE", VERCEL_GIT_COMMIT_SHA="abc123", SALLIMHA_RELEASE="def456")
    assert image.stdout.strip() == "def456"


def test_encryption_header_can_be_switched_off_with_none():
    # Vercel may refuse an empty value; "none" means the same: send no header (R2 does not document it).
    assert _settings("repr(s.MEDIA_S3_SSE)", MEDIA_S3_SSE="none").stdout.strip() == "''"
    assert _settings("repr(s.MEDIA_S3_SSE)").stdout.strip() == "'AES256'"


def test_the_bucket_keys_must_come_as_a_pair():
    result = _settings("s.MEDIA_S3_ACCESS_KEY_ID", MEDIA_S3_ACCESS_KEY_ID="only-the-id")
    assert result.returncode != 0 and "MEDIA_S3_ACCESS_KEY_ID and MEDIA_S3_SECRET_ACCESS_KEY" in result.stderr


def test_the_public_whatsapp_number_is_normalised_and_checked():
    assert _settings("s.WHATSAPP_DISPLAY_NUMBER", WHATSAPP_DISPLAY_NUMBER="+966 55 198-9418").stdout.strip() == \
        "+966551989418"
    bad = _settings("s.WHATSAPP_DISPLAY_NUMBER", WHATSAPP_DISPLAY_NUMBER="0551989418")
    assert bad.returncode != 0 and "WHATSAPP_DISPLAY_NUMBER must be an international number" in bad.stderr
