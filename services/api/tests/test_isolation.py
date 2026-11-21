"""A test run never reaches a real external service (B09-04): whatever the developer's shell exports, every test
starts with the fake WhatsApp transport, no WhatsApp token, local private storage and no Maps key. Tests that need
another value set it themselves (for example the S3 tests, which use an emulator)."""

import os
import subprocess
import sys


def test_real_integrations_are_switched_off_inside_tests(settings):
    assert settings.WHATSAPP_TRANSPORT == "fake" and settings.WHATSAPP_ACCESS_TOKEN == ""
    assert settings.MEDIA_STORAGE == "local" and settings.GOOGLE_MAPS_BROWSER_KEY == ""


def test_even_when_the_shell_exports_them():
    env = {**os.environ, "WHATSAPP_TRANSPORT": "cloud", "WHATSAPP_ACCESS_TOKEN": "real-looking-token",
           "MEDIA_STORAGE": "s3", "MEDIA_S3_BUCKET": "a-real-bucket", "GOOGLE_MAPS_BROWSER_KEY": "a-real-key"}
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                             "tests/test_isolation.py::test_real_integrations_are_switched_off_inside_tests"],
                            env=env, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout[-2000:]
