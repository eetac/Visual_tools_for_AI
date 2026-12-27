# 11. Complete execution, stopping and troubleshooting

This section summarizes how to run the full multi-agent system, stop it without losing configuration, and resolve the most common problems.

## 11.1. Run example 3 directly

Example 3 can be run without having done examples 1 and 2. You must have Docker Desktop, Kubernetes and Ollama installed and the `qwen3.5:9b` model downloaded.

Be in the `code/src/03-multi-agent-observability/` directory.

### 1. Prepare the environment

Start Docker Desktop and Ollama. Check that Kubernetes is active and that the selected context corresponds to the local cluster:

```bash
kubectl config current-context
kubectl get nodes
```

Check that Ollama's API responds:

**macOS and Linux (zsh/bash):**

```bash
curl http://localhost:11434/api/tags
```

**Windows (PowerShell 7):**

```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

If the Grafana LGTM container has not yet been created, follow [section 6.2](06_opentelemetry_grafana.md#62-installation-of-grafana-lgtm). If it already exists, start it:

```bash
docker start grafana-lgtm
```

Install Metrics Server if it is not already available, following [section 7.1](07_kubernetes_monitoring.md#71-metrics-server-and-resources).

Before deploying the Collector logs, check the Kubernetes runtime:

```bash
kubectl get nodes -o wide
```

Consult the `CONTAINER-RUNTIME` column and, if necessary, adapt the `k8s/otel-k8s-logs.yaml` file following the [section 8.1](08_loki_logging.md#81-collection-of-logs-with-opentelemetry). A single log manifest is used. Original configuration tested with Docker.

### 2. Deploy the multi-agent system

The following commands are common to macOS, Linux, and Windows.

Build the Docker image and deploy the three agents:

```bash
docker build -t agente-demo:multi-agent .
kubectl apply -f k8s/specialized-agents.yaml
kubectl apply -f k8s/supervisor-agent.yaml
```

Unfold Collectors from OpenTelemetry and HPA:

```bash
kubectl apply -f k8s/otel-k8s-metrics.yaml
kubectl apply -f k8s/otel-k8s-cluster.yaml
kubectl apply -f k8s/otel-k8s-logs.yaml --dry-run=server
kubectl apply -f k8s/otel-k8s-logs.yaml
kubectl apply -f k8s/flight-agent-hpa.yaml
```

No need to apply `k8s/deployment.yaml` as it corresponds to the previous examples. If the Deployment `agente-demo` still exists, it can be left with zero replicas.

### 3. Check deployment

Wait for agents and logs Collector to be available:

```bash
kubectl rollout status deployment/flight-agent
kubectl rollout status deployment/weather-agent
kubectl rollout status deployment/supervisor-agent
kubectl rollout status daemonset/otel-k8s-logs -n kube-system
```

Check Pods, HPA and Collectors:

```bash
kubectl get pods
kubectl get hpa
kubectl top pods
kubectl get pods -n kube-system
kubectl logs daemonset/otel-k8s-logs -n kube-system --tail=30
```

### 4. Submit a request and open Grafana

In a terminal, run:

```bash
kubectl port-forward service/supervisor-agent 8003:8000
```

Keep the terminal open, access [Swagger](http://localhost:8003/docs) and send a request to the supervisor.

In another terminal, start `ollama_monitor.py` with the instructions corresponding to the operating system of [section 9.3](09_ollama_monitoring.md#93-monitoring-of-ollama-resources).

Finally, open [Grafana](http://localhost:3000), check that data arrives in Explore, configure the correlation between Loki and Tempo according to section 8 and import the four dashboards from the following section.

## 11.2. Export and import dashboards

The four dashboards created during the practice are available in the folder [dashboards/](../code/src/03-multi-agent-observability/dashboards/). They can be imported directly into Grafana without having to create all 44 panels manually.

| File JSON                               | Main data source |
| ----------------------------------------- | ----------------------- |
| Multi-Agent Kubernetes Observability.json | Tempo                   |
| Kubernetes Infrastructure Monitoring.json | Prometheus              |
| Multi-Agent Kubernetes Logging.json       | Loki                    |
| Ollama Performance Monitoring.json        | Prometheus              |

### Import a dashboard

1. In Grafana, go to **Dashboards → New → Import**.
2. Select file JSON.
3. Check name and data sources.
4. Complete import.

After importing the dashboards, select a recent interval, for example **Last 5 minutes** or **Last 15 minutes**. In the Ollama dashboard, an automatic refresh of 10 s is recommended.

Also check the filters:

- **Observability:** select a request to view its trace.
- **Logging:** select All for Agent and Level. Enter a recent Trace ID if you want to consult a specific request.
- **Ollama:** select All under Agent to view metrics for all agents.

If any panel does not display data, review data sources and variables. If a JSON cannot be imported, check compatibility with the version of Grafana (the originals were exported as Grafana 13.3.0). Sections 6–9 explain how to create panels manually.

### Export a dashboard

Save the dashboard changes, open the share or export menu and select the export option in JSON format. Save the file with the appropriate name.

JSON files save dashboards and queries, but not trace history, metrics, or logs. They also do not replace the configuration of data sources. To retain local data, you must maintain the LGTM container and its volumes, taking into account the retention period.

## 11.3. Stop the exercise without losing settings

### Stop the system

First, stop the Ollama monitor and port-forwards with `Ctrl+C` in the corresponding terminals.

Run the following commands, common to macOS, Linux and Windows:

```bash
kubectl scale deployment supervisor-agent flight-agent weather-agent --replicas=0
kubectl get deployments
docker stop grafana-lgtm
ollama stop qwen3.5:9b
ollama ps
```

This stops agents and Grafana LGTM and unloads Ollama's model from memory, without removing it from disk. Deployments, Collectors and HPA are not removed. The HPA is reactivated when the Flight Agent is scaled back to a replica.

**macOS and Windows:**

Close Docker Desktop and Ollama from applications or menu bar or taskbar icons.

**Linux:**

If the services have been configured according to the installation sections, run:

```bash
sudo systemctl stop ollama
systemctl --user stop docker-desktop
```

If Ollama is running manually with `ollama serve`, stop it with `Ctrl+C`.

Do not delete the LGTM container, images or volumes if you want to resume the practice later.

### Resume work

**macOS and Windows:**

Open Docker Desktop and Ollama.

**Linux:**

If using the above services, run:

```bash
systemctl --user start docker-desktop
sudo systemctl start ollama
```

If using `ollama serve` manually, rerun it instead of starting the Ollama service.

**All systems:**

When Kubernetes and Ollama are available, run:

```bash
kubectl get nodes
docker start grafana-lgtm
kubectl scale deployment supervisor-agent flight-agent weather-agent --replicas=1
kubectl rollout status deployment/supervisor-agent
kubectl rollout status deployment/flight-agent
kubectl rollout status deployment/weather-agent
kubectl get pods
kubectl get hpa
kubectl top pods
kubectl get pods -n kube-system
```

Re-open port-forward:

```bash
kubectl port-forward service/supervisor-agent 8003:8000
```

In another terminal, start the Ollama monitor again according to section 9.3. You can now send requests and consult the dashboards.

## 11.4. Common problems and diagnosis

| Problem                                        | What to check?                                                                                         |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `Node NotReady` or connection error with kubectl | Check that Docker Desktop and Kubernetes are active and that the correct context is used.               |
| `ErrImageNeverPull`                             | Verify that image Docker exists with `docker image ls` and that the cluster has access to it.                |
| `CrashLoopBackOff`                              | Consult `kubectl describe pod` and `kubectl logs` to identify the error.                                 |
| Pod does not connect to Ollama                  | Check that Ollama is active and Pod can access `host.docker.internal:11434`.                   |
| Port-forward disconnected                       | Rerun port-forward command.                                                                 |
| `Metrics API not available`                     | Check Metrics Server (section 7.1).                                                                    |
| There are no metrics or traces on Grafana          | Check Grafana LGTM, the Collectors and the OTLP connection. Submit a new request.                        |
| Loki shows `Failed to open file`               | Revise file `k8s/otel-k8s-logs.yaml` according to section 8.1.                                           |
| Trace to logs shows no results               | Review Trace ID, time interval, and correlation settings Loki–Tempo.                    |
| `No data` in a log panel                  | Review Agent and Level filters and time range. If there are no errors, Error Details can be empty. |
| `NaN` in an average of Prometheus              | Generate more requests and extend the time interval.                                                       |
| CPU peaks are not visible                     | Review query step and collection frequency.                                              |
| `Namespace kube-system4 not found`              | The correct namespace is `kube-system`.                                                                    |
| `zsh: bad pattern`                              | Retype command without extraneous characters.                                                        |

To locate a problem, first check the Pods and the connection to Ollama. If the application works, review the OpenTelemetry Collectors and finally the queries and filters of Grafana.
