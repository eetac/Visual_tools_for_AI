"""Local Ollama host monitoring for macOS, Linux and Windows. Sends OTLP metrics to Grafana LGTM."""
import argparse
import json
import logging
import os
import signal
import subprocess
import threading
import sys
import time
from urllib.request import urlopen

from opentelemetry.metrics import Observation
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter

# Explicit suffixes keep units visible without relying on backend unit conversion.
METRICS = {
    "ollama_host_up": "Ollama /api/ps reachable (1=yes, 0=no)",
    "ollama_host_process_scan_up": "Process scan succeeded (1=yes, 0=no)",
    "ollama_host_process_count": "Number of matching Ollama processes",
    "ollama_host_cpu_percent": "Sum of process CPU percentages, 100 represents one logical CPU",
    "ollama_host_rss_bytes": "Sum of process RSS in bytes, can include shared pages",
    "ollama_host_loaded_models": "Number of models reported by /api/ps",
    "ollama_host_model_memory_bytes": "Sum of size reported by /api/ps",
    "ollama_host_model_vram_bytes": "Sum of size_vram reported by /api/ps, not additive to RSS",
    "ollama_host_target_model_loaded": "Configured model is loaded (1=yes, 0=no)",
    "ollama_host_target_model_context_tokens": "Configured model context length, 0 when unloaded",
}


def parse_processes(output):
    """Parse macOS ps output, including the Ollama app and its llama-server runner."""
    count, cpu, rss = 0, 0.0, 0
    for line in output.splitlines():
        parts = line.strip().split(None, 3)
        if len(parts) != 4:
            continue
        pid, pcpu, rss_kib, command = parts
        name = os.path.basename(command).lower()
        in_app = "/ollama.app/contents/" in command.lower()
        if not (name == "ollama" or (in_app and name in {"llama-server", "ollama"})):
            continue
        try:
            cpu += float(pcpu.replace(",", "."))
            rss += int(rss_kib) * 1024
            count += 1
        except ValueError:
            continue
    return {"ollama_host_process_count": count, "ollama_host_cpu_percent": cpu,
            "ollama_host_rss_bytes": rss}


# Linux/Windows: process CPU time differences, indexed by PID and creation time.
_previous_cpu = {}


def scan_portable_processes():
    import psutil
    global _previous_cpu
    processes = {}
    for proc in psutil.process_iter(["pid", "ppid", "name", "create_time"]):
        info = proc.info
        if info.get("name") and info.get("create_time") is not None:
            processes[proc.pid] = (proc, info)

    def name(info):
        return info["name"].lower().removesuffix(".exe")

    # Include the server/app, and llama-server runners only if they belong to it.
    roots = {pid for pid, (_, info) in processes.items()
             if name(info) in {"ollama", "ollama app"}}
    selected = set(roots)
    for pid, (_, info) in processes.items():
        if not name(info).startswith(("llama-server", "ollama_llama_server")):
            continue
        parent = info.get("ppid")
        visited = {pid}
        while parent in processes and parent not in visited:
            if parent in roots:
                selected.add(pid)
                break
            visited.add(parent)
            parent = processes[parent][1].get("ppid")

    now = time.monotonic()
    count, rss, cpu, measured = 0, 0, 0.0, 0
    current = {}
    for pid in selected:
        proc, info = processes[pid]
        key = (pid, info["create_time"])
        try:
            with proc.oneshot():
                times = proc.cpu_times()
                resident = proc.memory_info().rss
            used = times.user + times.system
        except (psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
        except psutil.AccessDenied as exc:
            raise OSError(f"Cannot inspect Ollama process {pid}") from exc
        count += 1
        rss += resident
        current[key] = (now, used)
        previous = _previous_cpu.get(key)
        if previous is not None and now > previous[0] and used >= previous[1]:
            cpu += 100 * (used - previous[1]) / (now - previous[0])
            measured += 1
    _previous_cpu = current
    result = {"ollama_host_process_count": count, "ollama_host_rss_bytes": rss}
    # No CPU reading until all currently observed processes have a baseline.
    if measured == count:
        result["ollama_host_cpu_percent"] = cpu
    return result


def model_metrics(models, target):
    matching = [m for m in models if target in (m.get("name"), m.get("model"))]
    result = {
        "ollama_host_loaded_models": len(models),
        "ollama_host_model_memory_bytes": sum(m.get("size") or 0 for m in models),
        "ollama_host_model_vram_bytes": sum(m.get("size_vram") or 0 for m in models),
        "ollama_host_target_model_loaded": int(bool(matching)),
    }
    if not matching:
        result["ollama_host_target_model_context_tokens"] = 0
    elif isinstance(matching[0].get("context_length"), int):
        result["ollama_host_target_model_context_tokens"] = matching[0]["context_length"]
    return result


def sample(api, target):
    data = {}
    try:
        if sys.platform == "darwin":
            output = subprocess.check_output(
                ["ps", "-axo", "pid=,pcpu=,rss=,comm="], text=True,
                env={**os.environ, "LC_ALL": "C"}, timeout=3,
            )
            data.update(parse_processes(output))
        else:
            data.update(scan_portable_processes())
        data["ollama_host_process_scan_up"] = 1
    except (OSError, subprocess.SubprocessError, ImportError) as exc:
        data["ollama_host_process_scan_up"] = 0
        logging.warning("Process scan failed: %s", exc)
    try:
        with urlopen(api.rstrip("/") + "/api/ps", timeout=3) as response:
            models = json.load(response)["models"]
        if not isinstance(models, list):
            raise ValueError("models is not a list")
        data.update(model_metrics(models, target))
        data["ollama_host_up"] = 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        data["ollama_host_up"] = 0
        logging.warning("Ollama API unavailable: %s", exc)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://localhost:11434")
    parser.add_argument("--endpoint", default="http://localhost:4318/v1/metrics")
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument("--interval", type=float, default=5.0)
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be positive")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    snapshot = sample(args.api, args.model)
    exporter = OTLPMetricExporter(endpoint=args.endpoint, timeout=5)
    reader = PeriodicExportingMetricReader(exporter, export_interval_millis=int(args.interval * 1000))
    provider = MeterProvider(resource=Resource.create({"service.name": "ollama-host-monitor"}),
                             metric_readers=[reader])
    meter = provider.get_meter("ollama.host.monitor")

    def callback_for(name):
        def observe(options):
            current = snapshot  # atomic reference to the most recent complete snapshot
            if name in current:
                attrs = {"model": args.model} if name.startswith("ollama_host_target_model_") else {}
                yield Observation(current[name], attrs)
        return observe

    gauges = [meter.create_observable_gauge(name, callbacks=[callback_for(name)], description=description)
              for name, description in METRICS.items()]
    logging.info("Monitoring %s -> %s every %gs (Ctrl+C to stop)", args.api, args.endpoint, args.interval)
    try:
        while not stop.is_set():
            def shown(key):
                return snapshot.get(key, "unavailable")
            logging.info("API=%s | models=%s | CPU=%s%% | RSS=%s bytes | model memory=%s bytes",
                         shown("ollama_host_up"), shown("ollama_host_loaded_models"),
                         shown("ollama_host_cpu_percent"), shown("ollama_host_rss_bytes"),
                         shown("ollama_host_model_memory_bytes"))
            if stop.wait(args.interval):
                break
            snapshot = sample(args.api, args.model)
    finally:
        provider.shutdown()
        logging.info("Monitor stopped. Ollama and Kubernetes were not stopped.")


if __name__ == "__main__":
    main()
