"""Gunicorn settings for the web process (the image's default command; ADR-0004). Loaded with `--config`."""

bind = "0.0.0.0:8000"
workers = 3
timeout = 30
# On SIGTERM (a deploy or a scale-down) workers stop taking new requests and finish the ones in flight for up to this
# long; every command is one database transaction, so a request cut off later is rolled back, never half-applied.
graceful_timeout = 30
accesslog = "-"
errorlog = "-"
# This log bypasses Django's masking filter (core/logging.py), so it carries the path only: no query string (Meta's
# webhook verification sends the verify token there; searches carry plates) and no referrer.
access_log_format = '%(h)s %(t)s "%(m)s %(U)s %(H)s" %(s)s %(b)s %(M)sms "%(a)s"'
