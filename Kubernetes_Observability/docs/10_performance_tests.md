# 10. Performance Tests and Results

In this section we will check how the performance of the application varies when we increase the number of agent replicas, when the model is already loaded in Ollama and when we send several requests at the same time.

## 10.1. Agent scaling comparison

Eight flight calculation requests were sent, with a maximum of two simultaneous requests, to compare Flight Agent performance with one and two replicas.

| Measure                           |   1 replica | 2 replicas |
| -------------------------------- | ----------: | ----------: |
| Requests completed            |           8 |           8 |
| Errors                           |           0 |           0 |
| Total time                      |     41.71s |     46.87s |
| Average response time          |     10.19s |     11.48 sec |
| Throughput (requests per second) | 0.192 req/s | 0.171 req/s |

With two replicas, Kubernetes split the requests between the two Pods (5 and 3). However, performance did not improve. A possible explanation is that all agents use the same Ollama server.

## 10.2. Prepare the Ollama benchmark

Three tests will be performed with the same request and the same model (`qwen3.5:9b`):

| Test               | What do we want to check?                                           |
| ------------------- | -------------------------------------------------------------- |
| Cold Start          | How long it takes to respond when the model is not yet loaded. |
| Warm Start          | How long to respond when the model is already loaded.        |
| Concurrent Requests | What happens when we send two requests at the same time.                   |

Before you begin, check that Grafana LGTM and Ollama's monitor are up and running, that there is a replica of each agent, and that the supervisor port forwarding (`localhost:8003`) is active. During the tests, keep the **Ollama Performance Monitoring** dashboard open.

From the `code/src/03-multi-agent-observability/` directory, run:

```bash
kubectl get deployments
kubectl get hpa
ollama ps
```

### Prepare requests

Follow only the instructions of the operating system you are using, both in preparation and in each of the three tests.

The same request will be used in all tests:

> Calculate the flight time for 480 NM at 320 knots and check the weather at LEBL.

The expected answer is a flight time of 90 minutes and the simulated weather of Barcelona.

#### macOS and Linux (zsh/bash)

Create a folder to save the results:

```bash
mkdir -p benchmark-ollama
```

Copy the following function to the terminal and keep it open during testing:

```bash
run_test() {
  echo "Test: $1"
  date "+%Y-%m-%d %H:%M:%S"
  curl -sS --max-time 180 \
    -X POST http://localhost:8003/chat \
    -H 'Content-Type: application/json' \
    -d '{"mensaje":"Calculate the flight time for 480 NM at 320 knots and check the weather at LEBL."}' \
    -o "benchmark-ollama/$1.json" \
    -w "HTTP: %{http_code}\nTotal response time: %{time_total} s\n" \
    | tee "benchmark-ollama/$1.txt"
}
```

This function sends a request to the supervisor and saves the response and the total time.

#### Windows (PowerShell 7)

```powershell
New-Item -ItemType Directory -Force benchmark-ollama | Out-Null
```

Use the file `benchmark_ollama.py` included in example 3, with the virtual environment prepared in [section 9.3](09_ollama_monitoring.md). Must have `curl.exe` available. No need to copy macOS/Linux's function.

The program can also be used in macOS and Linux with the virtual environment active (`python benchmark_ollama.py`).

### Test 1 — Cold Start

Unload the model from memory without removing it from disk. Check with `ollama ps` that it no longer appears and let the monitor collect at least one sample without the model before sending the request.

#### macOS and Linux (zsh/bash)

```bash
ollama stop qwen3.5:9b
ollama ps
# Confirm that the model is not loaded and wait for a sample from the monitor.
run_test cold_start
python3 -m json.tool benchmark-ollama/cold_start.json
ollama ps
```

#### Windows (PowerShell 7)

```powershell
ollama stop qwen3.5:9b
ollama ps
# Confirm that the model is not loaded and wait for a sample from the monitor.
.\.venv\Scripts\python.exe benchmark_ollama.py cold_start
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/cold_start.json
ollama ps
```

In this test, Ollama must reload the model before generating the response.

### Test 2 — Warm Start

Repeat the same request while the model is still loaded in memory.

#### macOS and Linux (zsh/bash)

```bash
ollama ps
run_test warm_start
python3 -m json.tool benchmark-ollama/warm_start.json
```

#### Windows (PowerShell 7)

```powershell
ollama ps
.\.venv\Scripts\python.exe benchmark_ollama.py warm_start
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/warm_start.json
```

So we can see if having the model loaded reduces the response time.

### Test 3 — Concurrent Requests

With the model still loaded, send two requests at once and compare the time of each with the total time of both.

#### macOS and Linux (zsh/bash)

```bash
ollama ps
time (
  run_test concurrent_1 &
  run_test concurrent_2 &
  wait
)
cat benchmark-ollama/concurrent_1.txt
cat benchmark-ollama/concurrent_2.txt
python3 -m json.tool benchmark-ollama/concurrent_1.json
python3 -m json.tool benchmark-ollama/concurrent_2.json
kubectl get deployments
kubectl get hpa
```

#### Windows (PowerShell 7)

```powershell
ollama ps
.\.venv\Scripts\python.exe benchmark_ollama.py concurrent
Get-Content benchmark-ollama/concurrent_1.txt
Get-Content benchmark-ollama/concurrent_2.txt
Get-Content benchmark-ollama/concurrent_wall.txt
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/concurrent_1.json
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/concurrent_2.json
kubectl get deployments
kubectl get hpa
```

Sending two requests at the same time does not necessarily mean that Ollama will run both inferences in parallel.

In all tests, verify that the response is correct, that the HTTP code is 200, and that both delegations return `ok=true`. The times measured correspond to the complete request to the supervisor, not to a single call to the model.

## 10.3. Consult the results by Trace ID

Note the start time and Trace ID of each request. In Grafana we can consult:

- **Tempo:** the path of the request through the agents and the time of each operation.

- **Loki:** the loading, prompt evaluation and model generation times.

- **Prometheus:** the evolution of CPU, memory and inference metrics.

In Grafana → Explore → Loki, use the following query and replace the Trace ID with that of the request you want to analyze:

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
```

**Optional query: show spawn times and rate only**

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
| line_format "{{.service_name}} | Load: {{.load_duration_ms}} ms | Prompt: {{.prompt_eval_duration_ms}} ms | Generation: {{.eval_duration_ms}} ms | Speed: {{.generation_tokens_per_second}} tok/s"
```

Select in Grafana a time interval that includes the four requests. To compare individual requests, use the Trace ID of each one.

## 10.4. Results obtained

All requests completed successfully: Agents calculated 90 minutes of flight time and returned simulated weather data for Barcelona. The same model and the same three Pods were used.

| Test        | Start time | Response time | HTTP |
| ------------ | ------------ | ----------------: | ---: |
| Cold Start   | 10:50:58     |           17.16 s |  200 |
| Warm Start   | 10:52:00     |           12.72 s |  200 |
| Concurrent request 1 | 10:52:45     |           19.51 s |  200 |
| Concurrent request 2 | 10:52:45     |           24.46 s |  200 |

The two concurrent requests completed in a combined time of 24.50 s.

![Comparison of total response times measured with curl.](img/benchmark.png)

**Interpretation of results**

- **Cold Start and Warm Start:** with the model already loaded, the response time is reduced by 25.88 % (4.44 s less).

- **Concurrent Requests:** average response time increases to 21.98 s, about 73% more than in Warm Start.

- **Throughput:** goes from 0.0786 req/s with one warm request to 0.0816 req/s with two concurrent requests. Slightly more requests are completed per second, but each takes longer to respond.

**Trace IDs of the original tests**

| Test        | Trace ID                           |
| ------------ | ---------------------------------- |
| Cold         | `9a8177c67287c1a98f33fac214561eea` |
| Warm         | `37c030b17891627a1b15f60ce786a29c` |
| Concurrent request 1 | `161fa5ba9ec7729ae90f64cf3f859219` |
| Concurrent request 2 | `cada3c0bfbc2c720fc14d5c4b24a5aa5` |

These identifiers correspond to the original installation and may not be available in another installation.

### Observations in Grafana

![Dashboard traces during testing activity.](img/benchmark-traces.png)

The dashboard shows six requests, 36 calls to the LLM and 22860 tokens in total. The supervisor is the agent that consumes the most tokens. The screenshot also includes other requests, not just the four in the benchmark.

During Ollama monitoring a speed of about 41 tokens/s, CPU spikes near 70% and a loaded model size of 4.44 GiB were observed. The memory graph allows you to see when the model is loaded and unloaded. At the end of the tests, the Flight Agent still had a replica and the HPA indicated 4% CPU, below the target of 50%.

Infrastructure measurements from a previous interval cannot be used to directly compare the CPU or memory of the three benchmark conditions.

### Conclusions

Testing shows that having the model loaded in Ollama can reduce response time. In contrast, sending multiple requests at once or increasing the number of agent replicas does not guarantee improved performance.

A possible explanation is that the agents share the same inference server, which can become a bottleneck.
