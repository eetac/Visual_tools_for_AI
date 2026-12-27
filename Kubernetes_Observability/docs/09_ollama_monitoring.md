# 9. Monitoring the Ollama server and inferences

## 9.1. What do we want to monitor?

The agents are running on Kubernetes, but the AI model is running on Ollama, outside the cluster. For this reason, Pod metrics do not show us all the resources consumed by the application.

In this section we will monitor two things:

- **Ollama resources:** CPU, memory and loaded models.
- **Model Performance:** Response time, load time and token generation speed.

Data is sent with OpenTelemetry to Prometheus and displayed in Grafana.

## 9.2. Consult the API of Ollama

First, check that Ollama is available and which models we have installed or loaded into memory.

**All systems:**

```bash
ollama --version
ollama list
ollama ps
```

We can also get this information in JSON format using API from Ollama.

**macOS and Linux:**

```bash
curl -sS http://localhost:11434/api/ps | python3 -m json.tool
```

**Windows (PowerShell 7):**

```powershell
Invoke-RestMethod http://localhost:11434/api/ps | ConvertTo-Json -Depth 20
```

If `models` is empty, Ollama is available but has no model loaded.

<details>
<summary>Check the processes of Ollama from the terminal (optional)</summary>

**macOS:**

```bash
ps -axo pid,pcpu,rss,comm | grep -i ollama
```

**Linux:**

```bash
ps -eo pid,pcpu,rss,comm,args | grep -Ei '[o]llama|[l]lama-server'
```

**Windows (PowerShell 7):**

```powershell
Get-Process | Where-Object { $_.ProcessName -match 'ollama|llama-server' } |
  Select-Object Id, ProcessName, CPU, WorkingSet64
```

IN PowerShell, `CPU` is the cumulative time of CPU in seconds, not a percentage.

</details>

### Test an inference

Sending a question directly to Ollama allows you to see how many tokens it generates and how long it takes to respond.

**macOS and Linux:**

```bash
curl -sS http://localhost:11434/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3.5:9b","messages":[{"role":"user","content":"Briefly explain what the ADS-B system is."}],"stream":false,"keep_alive":"10m"}' \
  | python3 -m json.tool
```

**Windows (PowerShell 7):**

```powershell
$body = @{
  model = 'qwen3.5:9b'
  messages = @(@{role='user'; content='Briefly explain what the ADS-B system is.'})
  stream = $false
  keep_alive = '10m'
} | ConvertTo-Json -Depth 10
Invoke-RestMethod -Uri http://localhost:11434/api/chat -Method Post `
  -ContentType 'application/json; charset=utf-8' -Body $body |
  ConvertTo-Json -Depth 20
```

The `stream: false` parameter returns the full response and `keep_alive: 10m` keeps the model loaded for ten minutes. This request does not go through the agents.

| API field          | Meaning                          |
| ---------------------- | ----------------------------------- |
| `total_duration`       | Total inference time.       |
| `load_duration`        | Model loading time.         |
| `prompt_eval_count`    | Input tokens.                   |
| `prompt_eval_duration` | Input processing time. |
| `eval_count`           | Tokens generated.                    |
| `eval_duration`        | Generation time.                 |

Ollama returns times in nanoseconds. To convert them to seconds, divide by 10⁹. The generation speed is calculated by dividing the generated tokens by the generation time in seconds.

In a direct test 733 tokens were generated at about 40 tokens/s, with a total duration of 22.58s. This test used a different context and reasoning configuration of the agents, so it is not directly comparable to the multi-agent system tests.

## 9.3. Monitoring of Ollama resources

File `ollama_monitor.py` is running on the same computer as Ollama, outside of Kubernetes. Every five seconds it polls system processes and loaded models. It doesn't make requests to the model, it just collects data.

```mermaid
flowchart TD
    A["System processes host<br/>ps (macOS) / psutil (Linux and Windows)"]
    B["Ollama API<br/>GET /api/ps"]
    A -->|Every 5 sec| C
    B -->|Every 5 sec| C
    C["ollama_monitor.py<br/>OpenTelemetry SDK"]
    C -->|OTLP HTTP /v1/metrics| D["OpenTelemetry Collector<br/>Grafana LGTM - Port 4318"]
    D --> E["Prometheus<br/>Metrics"]
    E --> F["Grafana - Port 3000<br/>Ollama Performance Monitoring"]
```

### Run monitor

With Ollama and Grafana LGTM running, go to the `code/src/03-multi-agent-observability/` directory. Create the virtual environment if it does not already exist and install the dependencies (Python 3.12).

**macOS and Linux:**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-host.txt
python -m pip check
python ollama_monitor.py
```

**Windows (PowerShell 7):**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-host.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe ollama_monitor.py
```

Leave this terminal open while testing. The monitor queries Ollama on port `11434` and sends metrics to port `4318`. If Ollama is running inside WSL or a container, you need to run the monitor where it can access its processes and adapt the telemetry endpoint.

### Check metrics in Grafana

Open [Grafana](http://localhost:3000) → **Explore → Prometheus**, enter the following query and select `Last 5 minutes`:

```promql
{__name__=~"ollama_host_.*"}
```

This query allows you to check if the metrics arrive. To see the values correctly, consult them separately.

| Metric                                   | Meaning                                   |
| ----------------------------------------- | -------------------------------------------- |
| `ollama_host_up`                          | API status: 1 active, 0 not responding.       |
| `ollama_host_process_scan_up`             | Process scan status.          |
| `ollama_host_process_count`               | Number of processes detected.               |
| `ollama_host_cpu_percent`                 | CPU usage by the processes.                |
| `ollama_host_rss_bytes`                   | Resident memory of processes.             |
| `ollama_host_loaded_models`               | Number of models loaded.                  |
| `ollama_host_model_memory_bytes`          | Reported memory of loaded models.     |
| `ollama_host_model_vram_bytes`            | Memory reported for GPU.                 |
| `ollama_host_target_model_loaded`         | Indicates whether the configured model is loaded. |
| `ollama_host_target_model_context_tokens` | Model context length.              |

> **Important:** CPU can exceed 100% if multiple cores are used. Process memory and model memory should not be added, because they can overlap. The monitor does not measure the actual activity of the GPU. If no data arrives, it should not be interpreted as zero consumption.

## 9.4. Monitoring the performance of inferences

In addition to the resources, we want to know how long the model takes to generate each response. File `app/telemetry.py` collects this information after each call to Ollama and sends it to Grafana via OpenTelemetry.

This data is also included in Tempo traces and Loki logs.

| Metric                                         | Meaning                         |
| ----------------------------------------------- | ---------------------------------- |
| `ollama_inference_total_seconds`                | Total inference time.          |
| `ollama_inference_load_seconds`                 | Model loading time.        |
| `ollama_inference_prompt_seconds`               | Prompt processing time.  |
| `ollama_inference_generation_seconds`           | Response generation time. |
| `ollama_inference_generation_tokens_per_second` | Tokens generated per second.         |

Metrics are histograms. Prometheus displays the suffixes `_count` (number of measurements), `_sum` (sum of values) and `_bucket` (distribution of values). To calculate an average we will mainly use `_sum` and `_count`.

The instrumentation is already built into Example 3. If [section 5.2](05_multi_agent.md#52-files-and-deployment) has been followed, there is no need to modify the code or rebuild the Docker image.

### Check metrics

Make a request to Supervisor Agent from [Swagger](http://localhost:8003/docs), to `POST /chat`:

```json
{
  "mensaje": "Calculate the flight time for 480 NM at 320 knots and check the weather at LEBL."
}
```

In **Grafana → Explore → Prometheus**, execute:

```promql
{__name__=~"ollama_inference_.*"}
```

To view the number of inferences logged per agent:

```promql
sum by (service_name) (ollama_inference_total_seconds_count)
```

To view the cumulative average inference time per agent:

```promql
sum by (service_name) (ollama_inference_total_seconds_sum)
/
sum by (service_name) (ollama_inference_total_seconds_count)
```

You can also consult the times of each inference in **Explore → Loki**:

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
```

Logs include durations in milliseconds and speed in tokens/s. If Ollama metadata is missing, invented durations are not recorded. In Tempo the `ollama.*` attributes of spans `llm.chat` can be consulted.

<details>
<summary>Update agents if code changes (optional)</summary>

From the directory in example 3:

```bash
docker build -t agente-demo:multi-agent-update .
kubectl set image deployment/flight-agent api=agente-demo:multi-agent-update
kubectl set image deployment/weather-agent api=agente-demo:multi-agent-update
kubectl set image deployment/supervisor-agent api=agente-demo:multi-agent-update
kubectl rollout status deployment/flight-agent
kubectl rollout status deployment/weather-agent
kubectl rollout status deployment/supervisor-agent
```

If you want to keep the change in future deployments, update the manifest tags as well. Replacing the Pods resets the counters and may require re-opening the port-forward. Keeping the previous image allows you to recover it if there are problems.

</details>

## 9.5. Dashboard 4 — Ollama Performance Monitoring

The [dashboard JSON](../code/src/03-multi-agent-observability/dashboards/Ollama%20Performance%20Monitoring.json) can be directly imported or created manually with the following queries.

### Dashboard configuration

| Parameter                   | Value                         |
| --------------------------- | ----------------------------- |
| Name                         | Ollama Performance Monitoring |
| Data source               | Prometheus                    |
| Recommended time interval | Last 15 minutes               |
| Refreshment recommended           | 10s                           |

Create a variable of type **Custom** named `Agent`, with options `supervisor-agent,flight-agent,weather-agent`. Enable **Multi-value** and **Include All option**, with `.+-agent` as Custom all value. Select `All` to see all three agents.

The variable only filters inferences. Ollama's resources are shared by all three agents.

### Dashboard panels

| Panel                                     | What it shows                                | Display / unit  |
| ------------------------------------------ | ----------------------------------------- | ----------------------- |
| 1. Ollama Status                           | If Ollama responds.                         | Stat / Online or Offline |
| 2. Loaded Models                           | Number of models loaded.               | Stat / integer            |
| 3. Average Inference Time                  | Average time by inference.               | Stat / s                |
| 4. Average Generation Speed                | Average spawn rate.           | Stat / tok/s            |
| 5. Ollama CPU Usage                        | Evolution of consumption of CPU.               | Time series / %         |
| 6. Ollama Memory Usage                     | Evolution of memory consumption.           | Time series / bytes IEC |
| 7. Average Inference Time by Agent (5 min) | Average time per agent.                    | Time series / s         |
| 8. Generation Speed by Agent (5 min)       | Average speed per agent.              | Time series / tok/s     |
| 9. Average Model Load Time                 | Average model loading time.         | Stat / s                |
| 10. Average Prompt Evaluation Time         | Average input processing time. | Stat / s                |
| 11. Average Token Generation Time          | Average spawn time.                 | Stat / s                |
| 12. Loaded Model Memory                    | Reported memory of loaded models.  | Stat / bytes IEC        |
| 13. Inference Calls by Agent               | Estimated count of inferences per agent. | Bar gauge / integer       |

Stat and Bar gauge panels use Instant queries, while Time series use Range queries. Use two decimal places for times and speeds, and `suffix: tok/s` for tokens per second. Stats use Last (not null) and Graph mode None, except for Loaded Model Memory (Area).

<details>
<summary>Questions PromQL and configuration of the 13 panels (manual creation)</summary>

Queries can also be found in [code/snippets/04_promql_ollama.md](../code/snippets/04_promql_ollama.md).

**1. Ollama Status**

```promql
ollama_host_up
```

Value mappings: `1 = Online` (green), `0 = Offline` (red). No value: `No monitoring data`.

**2. Loaded Models**

```promql
ollama_host_loaded_models
```

Blue color, 0 decimals.

**3. Average Inference Time**

```promql
sum(
  increase(ollama_inference_total_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

Unit seconds, 2 decimal places.

**4. Average Generation Speed**

```promql
sum(
  increase(ollama_inference_generation_tokens_per_second_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_generation_tokens_per_second_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

Unit `suffix: tok/s`, 2 decimal places. It is the average of the individual speeds.

**5. Ollama CPU Usage**

```promql
ollama_host_cpu_percent
```

Legend `CPU Usage`. Min step and Min interval: `5s`. 2px line, 20% padding. Minimum 0, no fixed maximum.

**6. Ollama Memory Usage**

```promql
ollama_host_rss_bytes
```

```promql
ollama_host_model_memory_bytes
```

Legends `Process Memory (RSS)` and `Model Memory`. Min step: `5s` in both queries. 15% fill opacity. Do not stack series.

**7. Average Inference Time by Agent (5 min)**

```promql
sum by (service_name) (
  rate(ollama_inference_total_seconds_sum{
    service_name=~"${Agent:regex}"
  }[5m])
)
/
sum by (service_name) (
  rate(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[5m])
)
```

Legend `{{service_name}}`, 15% padding. Average of the last five minutes.

**8. Generation Speed by Agent (5 min)**

```promql
sum by (service_name) (
  rate(ollama_inference_generation_tokens_per_second_sum{
    service_name=~"${Agent:regex}"
  }[5m])
)
/
sum by (service_name) (
  rate(ollama_inference_generation_tokens_per_second_count{
    service_name=~"${Agent:regex}"
  }[5m])
)
```

Legend `{{service_name}}`, 5% padding. Average of the last five minutes.

**9. Average Model Load Time**

```promql
sum(
  increase(ollama_inference_load_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_load_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

Blue color, 2 decimal places.

**10. Average Prompt Evaluation Time**

```promql
sum(
  increase(ollama_inference_prompt_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_prompt_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

Color yellow, 2 decimal places.

**11. Average Token Generation Time**

```promql
sum(
  increase(ollama_inference_generation_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_generation_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

Green color, 2 decimal places.

**12. Loaded Model Memory**

```promql
ollama_host_model_memory_bytes
```

Lilac color, 2 decimal places, Graph mode Area.

**13. Inference Calls by Agent**

```promql
sum by (service_name) (
  increase(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

Legend `{{service_name}}`. Horizontal orientation, Basic, blue color, minimum 0 and 0 decimals. Counting with `increase()` is approximate.

For Time series, use 2 px lines, minimum 0 and do not connect null values. `increase()` calculates increments within the selected range and `rate()` allows moving averages. Load, prompt, and spawn averages can only be directly compared to total time if they are based on the same inferences and the same interval.

</details>

### Results

Make several requests to the supervisor and observe the changes in the graphics. If `No data` or `NaN` appears, generate more requests and check that the metrics arrive. Missing data should not be replaced with zeros.

![Ollama dashboard: status, CPU and memory during testing.](img/ollama_resources.png)

![Ollama Dashboard: Inference Time, Speed and Stages.](img/ollama-detail.png)

An average speed of 41.71 tokens/s was observed during testing. The graphs show how memory increases when the model is loaded and how it stays loaded after responding.

When finished, save and export `Ollama Performance Monitoring.json`. The following section compares the response times with the model loaded, unloaded and with simultaneous requests.
