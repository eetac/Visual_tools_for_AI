# 5. Distributed multi-agent architecture

## 5.1. Separation of responsibilities

The next step is to split the application into three agents that run in separate Pods. The Supervisor Agent receives the user's request and decides which specialists to delegate tasks to. The Flight Agent calculates flight times. The Weather Agent queries a simulated weather table. Each agent has its own Deployment and Service, but they all use the same Docker image and the same Ollama server.

| Agent            | Python module       | Tools                               |
| ---------------- | ------------------ | ----------------------------------- |
| Supervisor Agent | app/supervisor.py  | ask_flight_agent, ask_weather_agent |
| Flight Agent     | app/specialized.py | calculate_flight_time               |
| Weather Agent    | app/specialized.py | get_weather                         |

`specialized.py` is shared by the two specialist agents. The `AGENT_ROLE` variable allows you to select the corresponding system instructions and tools. The supervisor uses `urllib.request` to delegate requests over HTTP to `http://flight-agent:8000/chat` and `http://weather-agent:8000/chat`. These names are resolved through the internal Kubernetes DNS. No port-forwarding is done between agents.

### System architecture

The figure below shows the complete multi-agent architecture,
the Pods and Services deployed to Kubernetes, the
communication ports and the connection to the local
Ollama server.

The observability infrastructure is also represented,
based on OpenTelemetry, Prometheus, Tempo, Loki and Grafana,
which is developed in detail in the subsequent sections.

<p align="center">
  <img src="img/multi_agent_kubernetes_architecture.svg" width="100%">
</p>

Each agent is listening on port 8000 within the cluster. Ports
8001, 8002 and 8003 allow agents to be accessed from the system
host via port-forward, while communications
between agents are performed directly through the Kubernetes
Services.

The supervisor does not directly calculate flight time or generate weather data, but instead uses delegation tools. In specialists, the LLM interprets the request data and selects the Python tool. In the case of meteorology, `get_weather` consults a local dictionary with dummy values for LEBL, LEMD, and LFPG. An unknown ICAO returns a structured error. The results of the tools are treated as data and the supervisor must indicate that the weather is not real.

## 5.2. Files and deployment

In the directory code/src/03-multi-agent-observability/ are all the files of the third example. From this point we will work with the same project to study the traces, metrics, logs and performance of Ollama.

Before deploying the agents, prepare Grafana LGTM following [section 6.2](06_opentelemetry_grafana.md#62-installation-of-grafana-lgtm) and return to this section.

```text
03-multi-agent-observability/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── agent.py
│   ├── specialized.py
│   ├── supervisor.py
│   ├── telemetry.py
│   └── logging_config.py
├── k8s/
│   ├── specialized-agents.yaml
│   ├── supervisor-agent.yaml
│   ├── otel-k8s-metrics.yaml
│   ├── otel-k8s-cluster.yaml
│   ├── otel-k8s-logs.yaml
│   └── flight-agent-hpa.yaml
├── dashboards/
├── Dockerfile
├── requirements.txt
├── requirements-host.txt
├── benchmark_ollama.py
└── ollama_monitor.py
```

`main.py` and `agent.py` are retained as the single agent entry point and code, reused from example 2. The single agent is not deployed with the manifests from the third example. The Dockerfile boots `main.py` by default, but the multi-agent manifests replace the boot order with Uvicorn with the `app.specialized:app` or `app.supervisor:app` module. `telemetry.py` centralizes the instrumentation and `logging_config.py` defines the format of the logs.

The required dependencies are in the requirements.txt file and are automatically installed when the Docker image is built. The requirements-host.txt file contains the dependencies needed to run the Ollama monitor outside of Kubernetes.

In case of incompatibility, you need to check the versions installed inside the image. The Ollama monitor uses the same dependencies as OpenTelemetry, but runs in a virtual environment on the host system. In Linux and Windows the monitor also uses psutil, declared in requirements-host.txt.

If the terminal is still in `code/src/02-agent-demo/`, execute `cd ../../..` to return to the root `Kubernetes_Observability/`. From this root, enter the directory of example 3 and build the image:

```bash
cd code/src/03-multi-agent-observability
docker build -t agente-demo:multi-agent .
kubectl apply -f k8s/specialized-agents.yaml
kubectl apply -f k8s/supervisor-agent.yaml
kubectl rollout status deployment/flight-agent
kubectl rollout status deployment/weather-agent
kubectl rollout status deployment/supervisor-agent
kubectl get deployments,pods,services
```

Images have `imagePullPolicy: Never`, so Kubernetes uses the built local image. The three containers are named `api`, listen on port 8000, and have a Service of type ClusterIP.

## 5.3. Individual tests and joint test

Specialists can be tested independently on separate terminals:

```bash
kubectl port-forward service/flight-agent 8001:8000
# In another terminal:
kubectl port-forward service/weather-agent 8002:8000
# In another terminal:
kubectl port-forward service/supervisor-agent 8003:8000
```

Open http://localhost:8001/docs, http://localhost:8002/docs and http://localhost:8003/docs. If any port is busy, stop the previous port-forward or use a free local port. For the final test only port 8003 is needed.

| Service     | Request POST /chat                                                                     | Expected result                                     |
| ---------- | -------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Flight     | Calculate the flight time for 480 NM at 320 knots.                                    | 90 minutes.                                           |
| Weather    | Check the weather at LEBL.                                                      | Barcelona: 21 °C, 12 kt, clear sky (simulated data). |
| Supervisor | Calculate the flight time for 480 NM at 320 knots and check the weather at LEBL. | Combination of both results and simulation warning.   |

Each request can also be written by terminal.

**macOS and Linux (zsh/bash)**

```bash
curl -sS -X POST http://localhost:8003/chat \
  -H 'Content-Type: application/json' \
  -d '{"mensaje":"Calculate the flight time for 480 NM at 320 knots and check the weather at LEBL."}' \
  | python3 -m json.tool
```

**Windows (PowerShell 7)**

```powershell
$body = @{
  mensaje = 'Calculate the flight time for 480 NM at 320 knots and check the weather at LEBL.'
} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8003/chat -Method Post `
  -ContentType 'application/json; charset=utf-8' -Body $body |
  ConvertTo-Json -Depth 20
```

The final version response contains `trace_id`, `agente`, `respuesta`, `modelo`, `pod`, `delegaciones`, and `datos_meteorologicos_simulados`. Delegations include the name of the supervisor tool, the `ok` state, the agent, the Pod that served the request, and the specialized tools. The Trace ID is shared by all three services and allows the response to be linked to Grafana.

In a typical run of the joint request, each of the three agents makes two calls to the LLM: the first to decide which tools are needed, and the second to generate the response after receiving its results. Six calls to the LLM, two delegations and four tool executions (two from the supervisor and one from each specialist) are observed. It is not a fixed number for any question - it depends on the behavior of the agent.
