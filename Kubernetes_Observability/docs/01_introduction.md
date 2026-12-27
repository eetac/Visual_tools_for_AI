# 1. Introduction

This manual introduces the deployment and monitoring of an agent-based artificial intelligence application using Docker, Kubernetes, and OpenTelemetry. The goal is to understand how you go from a local Python application to a distributed system with multiple services, how they communicate with each other, and how you can observe their inner workings.

The exercise starts with a simple container and a Kubernetes Pod. Next, a basic API is deployed, a local language model is embedded with Ollama, and the application is split into three agents. Finally, traces, metrics, and logs are added, Kubernetes scaling and self-healing are tested, and inference server performance is studied. The data is visualized through 4 Grafana dashboards.

The examples use LangChain and LangGraph to run agents with tools. This is not a real aeronautical planning system, the calculations are educational and the weather data is simulated. A API Key is not needed to run the local model.

## 1.1. Tools used in practice

The working path is the `Kubernetes_Observability` folder in the repository. To obtain it, if the repository is not yet available, run (all three systems):

```bash
git clone https://github.com/eetac/Visual_tools_for_AI.git
cd Visual_tools_for_AI/Kubernetes_Observability
```

The tools used throughout the practice are the following:

| Tool                  | Function in practice                                                 |
| --------------------- | -------------------------------------------------------------------- |
| Docker Desktop        | Building and running the local cluster and container images. |
| Kubernetes / kubectl  | Deployment, communication, replicas and management of Pods.             |
| FastAPI / Uvicorn     | HTTP API for each agent and Swagger interface.                         |
| LangChain / LangGraph | Agent execution, tool selection and execution flow management. |
| Ollama                | Local language model inference server.               |
| OpenTelemetry         | Instrumentation, collection and export of telemetry.              |
| Tempo                 | Storing and querying distributed traces with TraceQL.        |
| Prometheus            | Storing and querying metrics with PromQL.                   |
| Loki                  | Log storage and query with LogQL.                         |
| Grafana               | Exploration, correlation and visualization of the three data sources.   |
| Metrics Server        | Resource metrics for `kubectl top` and HPA.                   |

The material is organized into three consecutive examples. Each example has its own Dockerfile, dependencies and manifests. Numbering identifies teaching examples, not internal development reviews.

| Example                                | Directory within code/src/                                                 | Docker image              | Sections |
| -------------------------------------- | -------------------------------------------------------------------------- | -------------------------- | -------- |
| 1. Python API                          | [01-python-demo/](../code/src/01-python-demo/)                             | `agente-demo:python`       | 4.1      |
| 2. Agent with Ollama                    | [02-agent-demo/](../code/src/02-agent-demo/)                               | `agente-demo:single-agent` | 4.2      |
| 3. Multi-agent system and observability | [03-multi-agent-observability/](../code/src/03-multi-agent-observability/) | `agente-demo:multi-agent`  | 5–10     |

Sections 2 and 3 prepare the environment and introduce Kubernetes with Nginx. Then, examples 1 and 2 allow you to understand API and how an agent works before deploying example 3. This third example already contains all the Python instrumentation, sections 6–9 progressively explain how it works, how Collectors are deployed and how dashboards are built. There is no need to rebuild an image for each section. To run the complete system directly, follow section 11.

The commands for each example must be run from the corresponding directory, where the `Dockerfile` is located. The `code/src/...` command paths are relative to the `Kubernetes_Observability/` root, not the `docs/` folder. The original practice has been validated in macOS, the variants of Linux and Windows (PowerShell 7) are adaptations that have not been fully validated in these systems.
