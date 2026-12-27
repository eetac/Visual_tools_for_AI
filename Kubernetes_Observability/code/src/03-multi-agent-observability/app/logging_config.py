"""Write JSON logs to stdout and correlate them with the active OpenTelemetry context."""
import json
import logging
import os
import socket
import sys
from datetime import datetime, timezone

from opentelemetry import trace


class JsonFormatter(logging.Formatter):
    """Emit one JSON object per line without creating spans or exporting logs directly."""

    def format(self, record):
        context = trace.get_current_span().get_span_context()
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "service_name": os.getenv("OTEL_SERVICE_NAME", os.getenv("AGENT_ROLE", "supervisor") + "-agent"),
            "pod_name": socket.gethostname(),
            "event": getattr(record, "event", "application_log"),
            "message": record.getMessage(),
            "trace_id": format(context.trace_id, "032x") if context.is_valid else None,
            "span_id": format(context.span_id, "016x") if context.is_valid else None,
        }
        for key, value in getattr(record, "event_fields", {}).items():
            if key not in payload:
                payload[key] = value
        if record.exc_info and record.exc_info[0]:
            # Omit the exception message and traceback because they may
            # contain user data. The existing trace retains the diagnostic information.
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False, default=str)


def get_logger():
    """Application logger independent of Uvicorn and external libraries."""
    logger = logging.getLogger("kubernetes.agents")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False  # Prevent duplicate entries in the root logger.
    return logger


def log_event(level, event, message, *, exc_info=False, **fields):
    get_logger().log(level, message, exc_info=exc_info,
                     extra={"event": event, "event_fields": fields})
