"""Simulator, demo seeding and the fake transport can never be enabled outside local/test."""

import os
import subprocess
import sys

import pytest
from django.core.management import CommandError, call_command

FERNET = "dGVzdC1vbmx5LWZpZWxkLWtleS0zMi1ieXRlcy14eXo="  # a well-formed Fernet key, not the development one (test only)
DEPLOYED = {"DJANGO_SECRET_KEY": "x" * 50, "FIELD_ENCRYPTION_KEY": FERNET, "HASH_KEY": "h" * 32,
            "WHATSAPP_APP_SECRET": "s", "DATABASE_URL": "postgres://u:p@127.0.0.1:5432/x", "TRUSTED_PROXY_COUNT": "1",
            "DJANGO_ALLOWED_HOSTS": "app.example.test", "DJANGO_CSRF_TRUSTED_ORIGINS": "https://app.example.test",
            "WHATSAPP_ACCESS_TOKEN": "t", "WHATSAPP_PHONE_NUMBER_ID": "1", "WHATSAPP_VERIFY_TOKEN": "v"}


def _import_settings(drop=(), expr="s.SIMULATOR_ENABLED, s.WHATSAPP_TRANSPORT", **env):
    """Imports the settings in a fresh process with a deployment-like environment, minus the names in `drop`."""
    base = {k: v for k, v in os.environ.items()
            if not k.startswith(("SIMULATOR", "WHATSAPP", "SALLIMHA", "DJANGO_", "DATABASE_URL", "FIELD_", "HASH_",
                                 "GOOGLE_"))}
    base.update(DEPLOYED, SALLIMHA_ENV_FILE=os.devnull)  # never a developer's own .env
    base.update(env)
    for name in drop:
        base.pop(name, None)
    return subprocess.run([sys.executable, "-c", f"import sallimha.settings as s; print({expr})"], env=base,
                          capture_output=True, text=True, cwd=os.getcwd(), check=False)


def test_production_refuses_simulator_flag():
    result = _import_settings(SALLIMHA_ENV="production", SIMULATOR_ENABLED="1", WHATSAPP_TRANSPORT="cloud")
    assert result.returncode != 0 and "SIMULATOR_ENABLED" in result.stderr


def test_production_refuses_fake_transport():
    result = _import_settings(SALLIMHA_ENV="production", WHATSAPP_TRANSPORT="fake")
    assert result.returncode != 0 and "WHATSAPP_TRANSPORT" in result.stderr


def test_production_defaults_disable_simulator():
    result = _import_settings(SALLIMHA_ENV="staging")
    assert result.returncode == 0 and result.stdout.split() == ["False", "cloud"]


def test_seed_demo_refuses_outside_dev(settings, db):
    settings.IS_DEV = False
    with pytest.raises(CommandError):
        call_command("seed_demo")


@pytest.mark.parametrize("enabled,expected", [("0", "404"), ("1", "ok")])
def test_simulator_routes_not_registered_when_disabled(enabled, expected):
    """Resolves the real URL (the earlier check only inspected the last include and could pass vacuously)."""
    code = ("import django; django.setup(); from django.urls import resolve, Resolver404\n"
            "try:\n    resolve('/api/dev/sim/phones'); print('ok')\nexcept Resolver404:\n    print('404')")
    result = subprocess.run([sys.executable, "-c", code],
                            env={**os.environ, "SALLIMHA_ENV": "test", "SIMULATOR_ENABLED": enabled,
                                 "DJANGO_SETTINGS_MODULE": "sallimha.settings"},
                            capture_output=True, text=True, check=False)
    assert result.stdout.strip() == expected, result.stderr


@pytest.mark.parametrize("value", [None, "", "prod", "Production"])
def test_environment_must_be_named_explicitly(value):
    """R3: an unset or unknown SALLIMHA_ENV used to mean 'local' (simulator, fake transport, dev secrets)."""
    env = {} if value is None else {"SALLIMHA_ENV": value}
    result = _import_settings(**env)
    assert result.returncode != 0 and "SALLIMHA_ENV" in result.stderr


# --- start-up validation (engineering review B06, 19 Nov) ---------------------------------------------------------

@pytest.mark.parametrize("env", ["staging", "production"])
def test_debug_is_refused_outside_local_and_test(env):
    result = _import_settings(SALLIMHA_ENV=env, DJANGO_DEBUG="1")
    assert result.returncode != 0 and "DJANGO_DEBUG" in result.stderr


@pytest.mark.parametrize("missing", ["DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS", "DATABASE_URL"])
def test_hosts_origins_and_database_must_be_set_outside_local(missing):
    result = _import_settings(drop=[missing], SALLIMHA_ENV="staging")
    assert result.returncode != 0 and missing in result.stderr


def test_trusted_origins_must_be_https_outside_local():
    result = _import_settings(SALLIMHA_ENV="staging", DJANGO_CSRF_TRUSTED_ORIGINS="http://app.example.test")
    assert result.returncode != 0 and "https://" in result.stderr


@pytest.mark.parametrize("name,value", [("FIELD_ENCRYPTION_KEY", "not-a-fernet-key"), ("HASH_KEY", "short"),
                                        ("FIELD_ENCRYPTION_KEYS_PREVIOUS", "also-not-a-key")])
def test_malformed_or_weak_keys_are_refused_at_start(name, value):
    result = _import_settings(SALLIMHA_ENV="staging", **{name: value})
    assert result.returncode != 0 and name in result.stderr


@pytest.mark.parametrize("missing", ["WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_VERIFY_TOKEN"])
def test_production_requires_the_whatsapp_sender(missing):
    assert _import_settings(drop=[missing], SALLIMHA_ENV="production").returncode != 0
    staging = _import_settings(drop=[missing], SALLIMHA_ENV="staging")  # staging may run with WhatsApp BLOCKED
    assert staging.returncode == 0, staging.stderr


def test_a_complete_production_configuration_starts():
    result = _import_settings(SALLIMHA_ENV="production")
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["False", "cloud"]


def test_the_local_env_file_is_read_for_local_only_and_never_over_real_variables(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("SALLIMHA_ENV=local\nGOOGLE_MAPS_MAP_ID = 'from-file'\r\nLOG_LEVEL=DEBUG\n", encoding="utf-8")
    expr = "s.ENVIRONMENT, s.GOOGLE_MAPS_MAP_ID, __import__('os').environ.get('LOG_LEVEL')"
    local = _import_settings(drop=["DJANGO_ALLOWED_HOSTS"], expr=expr, SALLIMHA_ENV_FILE=str(env_file))
    assert local.returncode == 0, local.stderr
    assert local.stdout.split() == ["local", "from-file", "DEBUG"]
    real_wins = _import_settings(expr=expr, SALLIMHA_ENV_FILE=str(env_file), SALLIMHA_ENV="local", LOG_LEVEL="WARNING")
    assert real_wins.stdout.split() == ["local", "from-file", "WARNING"]
    deployed = _import_settings(expr=expr, SALLIMHA_ENV_FILE=str(env_file), SALLIMHA_ENV="staging")
    assert deployed.returncode == 0, deployed.stderr
    assert deployed.stdout.split()[:2] == ["staging", ""] or deployed.stdout.split()[0] == "staging"
    assert "from-file" not in deployed.stdout


@pytest.mark.parametrize(("name", "expr", "expected"), [
    ("CONSOLE_DIST", "s.CONSOLE_DIST.name", "dist"),  # never the current directory served as the site root
    ("MEDIA_ROOT_PRIVATE", "s.MEDIA_ROOT_PRIVATE.name", "media"),
    ("MEDIA_STORAGE", "s.MEDIA_STORAGE", "local"),
    ("STAFF_CHANNEL", "s.STAFF_CHANNEL", "app"),
    ("OUTBOX_TRANSIENT_RETRY_WINDOW_S", "s.OUTBOX_TRANSIENT_RETRY_WINDOW_S", "21600"),
    ("LOG_LEVEL", "s.LOGGING['root']['level']", "INFO"),
    ("SECURE_HSTS_SECONDS", "s.SECURE_HSTS_SECONDS", "3600"),
    ("WHATSAPP_TRANSPORT", "s.WHATSAPP_TRANSPORT", "cloud"),
])
def test_an_empty_value_means_the_documented_default(name, expr, expected):
    """Secret stores and .env files often hold `NAME=` with nothing after it: that is the default, not a crash, a
    blank or the current directory."""
    result = _import_settings(expr=expr, SALLIMHA_ENV="staging", **{name: ""})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected


def test_an_empty_proxy_count_is_not_an_explicit_choice():
    result = _import_settings(expr="s.TRUSTED_PROXY_COUNT", SALLIMHA_ENV="production", TRUSTED_PROXY_COUNT=" ")
    assert result.returncode != 0 and "TRUSTED_PROXY_COUNT must be set explicitly" in result.stderr


@pytest.mark.parametrize("name", ["TRUSTED_PROXY_COUNT", "SECURE_HSTS_SECONDS", "OUTBOX_TRANSIENT_RETRY_WINDOW_S"])
def test_a_number_that_is_not_a_number_is_named_in_the_error(name):
    result = _import_settings(SALLIMHA_ENV="staging", **{name: "ten"})
    assert result.returncode != 0 and f"{name} must be a whole number" in result.stderr


def test_an_unknown_whatsapp_transport_is_refused():
    result = _import_settings(SALLIMHA_ENV="staging", WHATSAPP_TRANSPORT="clod")
    assert result.returncode != 0 and "WHATSAPP_TRANSPORT must be cloud" in result.stderr


@pytest.mark.parametrize("env", ["staging", "production"])
def test_the_retired_valet_whatsapp_channel_is_refused_outside_local_and_test(env):
    """ADR-0011 retired the valet WhatsApp conversation; its code stays only for its tests (decision V1)."""
    result = _import_settings(SALLIMHA_ENV=env, STAFF_CHANNEL="whatsapp")
    assert result.returncode != 0 and "STAFF_CHANNEL=whatsapp" in result.stderr


@pytest.mark.parametrize("name", ["MEDIA_ROOT_PRIVATE", "CONSOLE_DIST"])
def test_a_relative_directory_is_relative_to_the_repository_not_the_working_directory(name):
    result = _import_settings(expr=f"s.{name} == s.REPO_ROOT / 'var' / 'x'", SALLIMHA_ENV="staging", **{name: "var/x"})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "True"


def test_only_local_and_test_connections_may_truncate_the_audit_table():
    expr = "s.DATABASES['default'].get('OPTIONS', {}).get('options', '')"
    deployed = _import_settings(expr=expr, SALLIMHA_ENV="staging")
    local = _import_settings(expr=expr, SALLIMHA_ENV="test")
    assert deployed.returncode == local.returncode == 0, deployed.stderr + local.stderr
    assert "allow_truncate" not in deployed.stdout and "sallimha.allow_truncate=on" in local.stdout


def test_database_url_options_such_as_sslmode_reach_the_driver():
    """A managed database's `?sslmode=require` must not be dropped silently."""
    result = _import_settings(expr="s.DATABASES['default']['OPTIONS']['sslmode']", SALLIMHA_ENV="production",
                              DATABASE_URL="postgres://u:p@db.example.test:5432/x?sslmode=require")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "require"


@pytest.mark.parametrize("name", ["DJANGO_SECRET_KEY", "FIELD_ENCRYPTION_KEY", "HASH_KEY", "WHATSAPP_APP_SECRET"])
def test_the_development_values_in_the_source_are_refused_when_deployed(name):
    """B12-02: they are public (they are in the repository); some are long enough and well-formed enough to pass the
    other checks."""
    from django.conf import settings

    value = settings.DEV_ONLY_VALUES[name]
    result = _import_settings(SALLIMHA_ENV="staging", **{name: value})
    assert result.returncode != 0 and f"{name} is the development value" in result.stderr


def test_the_demo_reset_refuses_a_database_that_is_not_on_this_machine(db):
    """B12-08: `seed_demo --reset` empties every table; with a local .env it must never reach a remote database."""
    from django.db import connection

    host = connection.settings_dict["HOST"]
    connection.settings_dict["HOST"] = "db.example.test"
    try:
        with pytest.raises(CommandError, match="this machine"):
            call_command("seed_demo", "--reset")
    finally:
        connection.settings_dict["HOST"] = host
