# Kubernetes and AI observability

This manual introduces the concepts and tools needed to deploy and monitor artificial intelligence applications with Docker, Kubernetes, and OpenTelemetry. The guide covers the creation of the first Pods, the deployment of a multi-agent system with Ollama and the visualization of traces, metrics and logs in Grafana.

The guide includes practical examples and instructions for macOS, Linux and Windows (PowerShell 7).

## Table of contents

1. [Introduction and objectives](./docs/01_introduction.md)
2. [Docker and Kubernetes: concepts and installation](./docs/02_docker_kubernetes.md)
3. [First Pod, Deployment and Service](./docs/03_pods_deployments_services.md)
4. [Python application and first AI agent](./docs/04_python_agent.md)
   - [Appendix: Ollama installation and configuration](./docs/04_appendix_ollama_installation.md)
5. [Distributed multi-agent architecture](./docs/05_multi_agent.md)
6. [OpenTelemetry, Grafana LGTM and distributed traces](./docs/06_opentelemetry_grafana.md)
7. [Kubernetes metrics, resources, scaling and HPA](./docs/07_kubernetes_monitoring.md)
8. [Loki, structured logs and correlation with Tempo](./docs/08_loki_logging.md)
9. [Monitoring the Ollama server and inference performance](./docs/09_ollama_monitoring.md)
10. [Performance tests and results](./docs/10_performance_tests.md)
11. [Running, stopping and troubleshooting the full system](./docs/11_execution_and_troubleshooting.md)

## Practical examples

- [Example 1: Python API](./code/src/01-python-demo/)
- [Example 2: AI Agent with Ollama](./code/src/02-agent-demo/)
- [Example 3: Multi-agent system and observability](./code/src/03-multi-agent-observability/)

Each example includes the Python code, dependencies, Dockerfile, and YAML files required for deployment.

To run the full multi-agent system directly, see [section 11](./docs/11_execution_and_troubleshooting.md#111-run-example-3-directly).

## Supplementary material

- [TraceQL, PromQL and LogQL queries](./code/snippets/)
- [Dashboards from Grafana ready to import](./code/src/03-multi-agent-observability/dashboards/)
- [Screenshots and diagrams from the exercises](./docs/img/)
