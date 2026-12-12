from datetime import timedelta

import pytest
from django.utils import timezone

from core.models import WorkerHeartbeat


@pytest.mark.django_db
def test_healthz_ok(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.django_db
def test_readyz_503_without_worker_heartbeat(client):
    response = client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["db"] == "ok"
    assert body["worker"] == "missing"


@pytest.mark.django_db
def test_readyz_503_with_stale_heartbeat(client, settings):
    WorkerHeartbeat.objects.create(
        worker_id="w1", beat_at=timezone.now() - timedelta(seconds=settings.WORKER_HEARTBEAT_STALE_SECONDS + 1))
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["worker"] == "stale"


@pytest.mark.django_db
def test_readyz_ok_with_fresh_heartbeat_reports_whatsapp_separately(client):
    WorkerHeartbeat.objects.create(worker_id="w1", beat_at=timezone.now())
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["worker"] == "ok"
    assert body["whatsapp"] == "simulated"


@pytest.mark.django_db
def test_healthz_names_the_release_it_runs(client, settings):
    """A smoke test must prove it reached the exact released version (CLAUDE.md, delivery sequence)."""
    settings.RELEASE = "4f2a9c1"
    assert client.get("/healthz").json() == {"status": "ok", "release": "4f2a9c1"}


def test_the_release_comes_from_the_image_and_defaults_to_unknown():
    from tests.test_production_guards import _import_settings

    assert _import_settings(expr="s.RELEASE", SALLIMHA_ENV="staging").stdout.strip() == "unknown"
    assert _import_settings(expr="s.RELEASE", SALLIMHA_ENV="staging",
                            SALLIMHA_RELEASE="4f2a9c1").stdout.strip() == "4f2a9c1"


@pytest.mark.django_db
def test_request_mode_judges_the_worker_by_the_minute_tick_only(client, settings):
    # ADR-0017: passes after requests also beat; only the tick proves deadlines and alerts still run.
    settings.WORKER_MODE = "request"
    WorkerHeartbeat.objects.create(worker_id="request", beat_at=timezone.now())
    assert client.get("/readyz").json()["worker"] == "missing"
    WorkerHeartbeat.objects.create(
        worker_id="cron", beat_at=timezone.now() - timedelta(seconds=settings.WORKER_HEARTBEAT_STALE_SECONDS + 1))
    assert client.get("/readyz").json()["worker"] == "stale"
    WorkerHeartbeat.objects.filter(worker_id="cron").update(beat_at=timezone.now())
    assert client.get("/readyz").json()["worker"] == "ok"


@pytest.mark.django_db
def test_readyz_reports_misconfigured_photo_storage_without_failing_readiness(client, settings):
    """A placeholder left in the R2 endpoint (`https://<account-id>.r2…`) made every photo upload a 500."""
    from ops.services import media

    settings.MEDIA_STORAGE, settings.MEDIA_S3_BUCKET = "s3", "synthetic-bucket"
    settings.MEDIA_S3_ENDPOINT_URL = "https://<account-id>.r2.cloudflarestorage.com"
    media.reset_storage()
    try:
        body = client.get("/readyz").json()
        assert body["photos"] == "misconfigured"
    finally:
        media.reset_storage()
