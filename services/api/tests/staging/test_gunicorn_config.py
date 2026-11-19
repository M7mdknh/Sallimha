"""The web server's own access log bypasses Django's masking filter, so it must never contain a query string or a
referrer: Meta's webhook verification sends the verify token as `?hub.verify_token=…`, and searches carry plates."""

import runpy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

from gunicorn.config import Config
from gunicorn.glogging import Logger

CONF = Path(__file__).resolve().parents[2] / "gunicorn.conf.py"


def test_the_access_log_leaves_out_query_strings_and_referrers():
    conf = runpy.run_path(str(CONF))
    cfg = Config()
    for name in ("access_log_format", "accesslog"):
        cfg.set(name, conf[name])
    environ = {"REQUEST_METHOD": "GET", "RAW_URI": "/webhooks/whatsapp?hub.verify_token=SECRET-VALUE",
               "PATH_INFO": "/webhooks/whatsapp", "QUERY_STRING": "hub.verify_token=SECRET-VALUE",
               "SERVER_PROTOCOL": "HTTP/1.1", "REMOTE_ADDR": "10.0.0.1",
               "HTTP_REFERER": "https://valet.example.test/?q=SECRET-VALUE", "HTTP_USER_AGENT": "probe"}
    response = SimpleNamespace(status="200 OK", sent=12, headers=[])
    request = SimpleNamespace(headers=[("REFERER", "https://valet.example.test/?q=SECRET-VALUE")])
    line = cfg.access_log_format % Logger(cfg).atoms(response, request, environ, timedelta(milliseconds=7))
    assert "SECRET-VALUE" not in line
    assert "GET /webhooks/whatsapp HTTP/1.1" in line and " 200 " in line


def test_shutdown_lets_requests_finish_and_the_server_logs_to_stdout():
    conf = runpy.run_path(str(CONF))
    assert conf["graceful_timeout"] >= conf["timeout"] and conf["accesslog"] == "-" and conf["errorlog"] == "-"
