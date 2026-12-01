# file: app/logging_setup.py
import logging

from app.middleware import request_id_var


class RequestIdFilter(logging.Filter):
    """Adds the current request id to every log record, so the formatter can print it."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True   # True = keep the record


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()   # write to the console (stderr)
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"))

    root = logging.getLogger()
    root.handlers[:] = [handler]   # replace, so calling this twice doesn't print every line twice
    root.setLevel(level)
