"""Logs JSON a stdout, correlacionados con el contexto OpenTelemetry activo."""
import json
import logging
import os
import socket
import sys
from datetime import datetime, timezone

from opentelemetry import trace


class JsonFormatter(logging.Formatter):
    """Un objeto JSON por línea, no crea spans ni exporta logs directamente."""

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
            # No ponemos el mensaje de la excepción ni el traceback: pueden
            # contener datos del usuario. La traza existente conserva su diagnóstico.
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False, default=str)


def get_logger():
    """Logger de aplicación separado de Uvicorn y de las librerías externas."""
    logger = logging.getLogger("kubernetes.agents")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False  # Evita duplicar logs en el logger raíz.
    return logger


def log_event(level, event, message, *, exc_info=False, **fields):
    get_logger().log(level, message, exc_info=exc_info,
                     extra={"event": event, "event_fields": fields})
