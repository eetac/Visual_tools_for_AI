"""Shared agent instrumentation that preserves the business logic."""
import os
import socket
import json
import logging
from time import perf_counter

from app.logging_config import log_event

from langchain.agents.middleware import wrap_model_call, wrap_tool_call
from langchain_core.messages import AIMessage, ToolMessage
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import Status, StatusCode

tracer = trace.get_tracer("kubernetes.agents")
meter = metrics.get_meter("kubernetes.agents.ollama")

# Explicit suffixes keep metric names consistent with the host monitor.
# Histograms retain sum/count per pod, so averages can be combined correctly.
_DURATION_FIELDS = {
    "total_duration": "ollama_inference_total_seconds",
    "load_duration": "ollama_inference_load_seconds",
    "prompt_eval_duration": "ollama_inference_prompt_seconds",
    "eval_duration": "ollama_inference_generation_seconds",
}
_duration_histograms = {
    key: meter.create_histogram(name, description=f"Ollama {key} in seconds")
    for key, name in _DURATION_FIELDS.items()
}
_generation_speed = meter.create_histogram(
    "ollama_inference_generation_tokens_per_second",
    description="Generation tokens per second for each completed Ollama inference",
)


def record_ollama_inference(message, span, fallback_model):
    """Use native Ollama metadata, not client-side latency or estimated times."""
    metadata = message.response_metadata or {}
    model = metadata.get("model") or metadata.get("model_name") or fallback_model
    attrs = {"model": str(model)}
    fields = {}
    for key, instrument in _duration_histograms.items():
        value = metadata.get(key)
        if type(value) is int and value >= 0:
            seconds = value / 1e9
            instrument.record(seconds, attrs)
            fields[key + "_ms"] = round(seconds * 1000, 3)
            span.set_attribute("ollama." + key + "_ns", value)
    count = metadata.get("eval_count")
    duration = metadata.get("eval_duration")
    if type(count) is int and count >= 0 and type(duration) is int and duration > 0:
        speed = count / (duration / 1e9)
        _generation_speed.record(speed, attrs)
        fields["generation_tokens_per_second"] = round(speed, 3)
        span.set_attribute("ollama.generation_tokens_per_second", speed)
    fields["ollama_metadata_available"] = bool(fields)
    return fields


def configure_telemetry(app, role):
    """Use one provider and one exporter per process. Probes generate no traces."""
    resource = Resource.create({
        "service.name": os.getenv("OTEL_SERVICE_NAME", f"{role}-agent"),
        "service.instance.id": socket.gethostname(),
        "k8s.pod.name": socket.gethostname(),
        "agent.role": role,
    })
    provider = TracerProvider(resource=resource, sampler=ALWAYS_ON)
    exporter = OTLPSpanExporter(
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
                           "http://host.docker.internal:4318/v1/traces"),
        timeout=5,
    )
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    metric_exporter = OTLPMetricExporter(
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_METRICS_ENDPOINT",
                           "http://host.docker.internal:4318/v1/metrics"),
        timeout=5,
    )
    reader = PeriodicExportingMetricReader(metric_exporter, export_interval_millis=5000)
    metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[reader]))
    # Inbound instrumentation automatically extracts traceparent.
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider,
                                      excluded_urls="/health,/docs,/openapi.json,/redoc")


def current_trace_id():
    context = trace.get_current_span().get_span_context()
    return format(context.trace_id, "032x") if context.is_valid else None


@wrap_model_call
def trace_model(request, handler):
    """Record one span per actual model call, including token counts when Ollama reports them."""
    with tracer.start_as_current_span("llm.chat") as span:
        span.set_attribute("gen_ai.provider.name", "ollama")
        span.set_attribute("gen_ai.request.model", os.getenv("OLLAMA_MODEL", "qwen3.5:9b"))
        started = perf_counter()
        model = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
        log_event(logging.INFO, "llm_started", "LLM call started", model=model)
        try:
            response = handler(request)
        except Exception:
            log_event(logging.ERROR, "llm_failed", "LLM call failed", model=model,
                      exc_info=True, duration_ms=round((perf_counter() - started) * 1000, 2))
            raise
        token_fields = {}
        inference_fields = {}
        messages = [response] if isinstance(response, AIMessage) else getattr(response, "result", [])
        for message in messages:
            if not isinstance(message, AIMessage):
                continue
            # ModelResponse normally contains one AIMessage per invocation.
            # Record the native metrics only once, not for individual stream chunks.
            if not inference_fields:
                inference_fields = record_ollama_inference(message, span, model)
            usage = message.usage_metadata or {}
            for key, attribute in (("input_tokens", "gen_ai.usage.input_tokens"),
                                   ("output_tokens", "gen_ai.usage.output_tokens"),
                                   ("total_tokens", "agent.usage.total_tokens")):
                if isinstance(usage.get(key), int):
                    span.set_attribute(attribute, usage[key])
                    token_fields[key] = token_fields.get(key, 0) + usage[key]
            if message.tool_calls:
                span.set_attribute("agent.selected_tools", [call["name"] for call in message.tool_calls])
        log_event(logging.INFO, "llm_completed", "LLM call completed", model=model,
                  duration_ms=round((perf_counter() - started) * 1000, 2),
                  **token_fields, **inference_fields)
        return response


@wrap_tool_call
def trace_tool(request, handler):
    """Record one span per tool and detect failures returned as JSON."""
    name = request.tool_call["name"]
    with tracer.start_as_current_span(f"tool.{name}") as span:
        span.set_attribute("gen_ai.tool.name", name)
        started = perf_counter()
        log_event(logging.INFO, "tool_started", "Tool started", tool=name)
        try:
            result = handler(request)
        except Exception:
            log_event(logging.ERROR, "tool_failed", "Tool failed", tool=name,
                      exc_info=True, duration_ms=round((perf_counter() - started) * 1000, 2))
            raise
        failed = False
        if isinstance(result, ToolMessage):
            if getattr(result, "status", None) == "error":
                span.set_status(Status(StatusCode.ERROR, "Tool error"))
                failed = True
            if isinstance(result.content, str):
                try:
                    payload = json.loads(result.content)
                except ValueError:
                    payload = None
                if isinstance(payload, dict) and (payload.get("ok") is False or "error" in payload):
                    span.set_status(Status(StatusCode.ERROR, "Tool returned an error"))
                    failed = True
        log_event(logging.ERROR if failed else logging.INFO,
                  "tool_failed" if failed else "tool_completed",
                  "Tool returned an error" if failed else "Tool completed",
                  tool=name, duration_ms=round((perf_counter() - started) * 1000, 2))
        return result
