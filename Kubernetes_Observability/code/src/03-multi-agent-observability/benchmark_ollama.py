"""Run the manual's benchmark with curl on macOS, Linux or Windows."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

MESSAGE = "Calcula el tiempo de vuelo para 480 NM a 320 nudos y consulta la meteorología de LEBL."


def run_test(name, output, curl, url, body_path, barrier=None):
    response = output / f"{name}.json"
    result = output / f"{name}.txt"
    response.unlink(missing_ok=True)
    if barrier is not None:
        barrier.wait(timeout=10)
    started = datetime.now().astimezone().isoformat(timespec="seconds")
    completed = subprocess.run([
        curl, "-sS", "--max-time", "180", "-X", "POST", url,
        "-H", "Content-Type: application/json; charset=utf-8",
        "--data-binary", f"@{body_path}", "-o", str(response),
        "-w", "HTTP: %{http_code}\nTotal response time: %{time_total} s\n",
    ], capture_output=True, text=True, check=False)
    text = f"Test: {name}\n{started}\n{completed.stdout}"
    if completed.stderr:
        text += completed.stderr
    result.write_text(text, encoding="utf-8")
    print(text, end="\n", flush=True)
    if completed.returncode or "HTTP: 200\n" not in completed.stdout:
        raise RuntimeError(f"Request failed: {name}; see {result}")
    payload = json.loads(response.read_text(encoding="utf-8"))
    delegations = payload.get("delegaciones", [])
    expected = {"ask_flight_agent", "ask_weather_agent"}
    successful = {d.get("herramienta_supervisor") for d in delegations if d.get("ok") is True}
    if not expected.issubset(successful) or not all(d.get("ok") is True for d in delegations):
        raise RuntimeError(f"Unexpected or failed delegations: {name}; see {response}")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test", choices=["cold_start", "warm_start", "concurrent"])
    parser.add_argument("--url", default="http://localhost:8003/chat")
    parser.add_argument("--output", type=Path, default=Path("benchmark-ollama"))
    args = parser.parse_args()
    curl = shutil.which("curl.exe" if sys.platform == "win32" else "curl")
    if curl is None:
        parser.error("curl executable not found")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    body_path = output / "request.json"
    body_path.write_text(json.dumps({"mensaje": MESSAGE}, ensure_ascii=False), encoding="utf-8")
    if args.test != "concurrent":
        run_test(args.test, output, curl, args.url, body_path)
        return
    barrier = threading.Barrier(2)
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_test, name, output, curl, args.url, body_path, barrier)
                   for name in ("concurrent_1", "concurrent_2")]
        for future in futures:
            future.result()
    elapsed = time.perf_counter() - started
    text = f"Concurrent wall time: {elapsed:.6f} s\n"
    (output / "concurrent_wall.txt").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
