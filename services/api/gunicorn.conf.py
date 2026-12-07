"""Gunicorn settings for the web process (the image's default command; ADR-0004). Loaded with `--config`."""

from gunicorn.glogging import Logger


class PathOnlyAccessLogger(Logger):
    """The access log bypasses Django's masking filter (core/logging.py), so it carries the path only, exactly as it
    arrived: still percent-encoded, so an encoded line break cannot split a line and forge another (B12-01), and
    without the query string (Meta's webhook verification sends the verify token there; searches carry plates)."""

    def atoms(self, resp, req, environ, request_time):
        atoms = super().atoms(resp, req, environ, request_time)
        atoms["U"] = (environ.get("RAW_URI") or "-").split("?", 1)[0]
        return atoms


bind = "0.0.0.0:8000"
workers = 3
timeout = 30
# On SIGTERM workers stop taking requests and finish the ones in flight for up to this long (gunicorn's default,
# stated so a change is deliberate). Each command is one database transaction, so a request cut off is rolled back,
# never half-applied. The hosting platform's stop grace period must be longer than this.
graceful_timeout = 30
accesslog = "-"
errorlog = "-"
logger_class = PathOnlyAccessLogger
# No query string (%(q)s, %(r)s) and no referrer (%(f)s); %(U)s is the encoded path set above.
access_log_format = '%(h)s %(t)s "%(m)s %(U)s %(H)s" %(s)s %(b)s %(M)sms "%(a)s"'
