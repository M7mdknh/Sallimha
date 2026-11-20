"""The web server's own access log bypasses Django's masking filter, so it must never contain a query string or a
referrer: Meta's webhook verification sends the verify token as `?hub.verify_token=…`, and searches carry plates."""

import runpy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

from gunicorn.config import Config

CONF = Path(__file__).resolve().parents[2] / "gunicorn.conf.py"


def test_the_access_log_leaves_out_query_strings_and_referrers():
    conf = runpy.run_path(str(CONF))
    environ = {"REQUEST_METHOD": "GET", "RAW_URI": "/webhooks/whatsapp?hub.verify_token=SECRET-VALUE",
               "PATH_INFO": "/webhooks/whatsapp", "QUERY_STRING": "hub.verify_token=SECRET-VALUE",
               "SERVER_PROTOCOL": "HTTP/1.1", "REMOTE_ADDR": "10.0.0.1",
               "HTTP_REFERER": "https://valet.example.test/?q=SECRET-VALUE", "HTTP_USER_AGENT": "probe"}
    response = SimpleNamespace(status="200 OK", sent=12, headers=[])
    request = SimpleNamespace(headers=[("REFERER", "https://valet.example.test/?q=SECRET-VALUE")])
    line = _line(conf, environ, response, request)
    assert "SECRET-VALUE" not in line
    assert "GET /webhooks/whatsapp HTTP/1.1" in line and " 200 " in line


def _line(conf, environ, response=None, request=None):
    cfg = Config()
    for name in ("access_log_format", "accesslog", "logger_class"):
        if name in conf:
            cfg.set(name, conf[name])
    response = response or SimpleNamespace(status="404 Not Found", sent=0, headers=[])
    request = request or SimpleNamespace(headers=[])
    return cfg.access_log_format % cfg.logger_class(cfg).atoms(response, request, environ, timedelta(milliseconds=7))


def test_an_encoded_line_break_in_the_path_cannot_forge_a_log_line():
    """B12-01: gunicorn decodes the path, so `%0D%0A` became a real line break and a second, fake access line."""
    conf = runpy.run_path(str(CONF))
    environ = {"REQUEST_METHOD": "GET", "RAW_URI": "/x%0D%0A10.0.0.9%20%22POST%20/api/forged%22?token=SECRET-VALUE",
               "PATH_INFO": '/x\r\n10.0.0.9 "POST /api/forged"', "QUERY_STRING": "token=SECRET-VALUE",
               "SERVER_PROTOCOL": "HTTP/1.1", "REMOTE_ADDR": "10.0.0.1"}
    line = _line(conf, environ)
    assert "\n" not in line and "\r" not in line and "SECRET-VALUE" not in line
    assert "/x%0D%0A10.0.0.9" in line  # logged as it arrived, still encoded


def test_the_server_logs_to_stdout():
    conf = runpy.run_path(str(CONF))
    assert conf["accesslog"] == "-" and conf["errorlog"] == "-"
