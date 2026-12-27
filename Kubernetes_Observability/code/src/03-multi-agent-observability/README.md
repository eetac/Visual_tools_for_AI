# Example 3 — Multi-agent system and observability

This example contains all three agents, full instrumentation with OpenTelemetry, manifests for Kubernetes, Collectors and the monitor for Ollama. The local image is `agente-demo:multi-agent`.

Follow sections [5–10 of the ](../../../docs/05_multi_agent.md) manual to understand and configure each stage, or [section 11.1](../../../docs/11_execution_and_troubleshooting.md#111-run-example-3-directly) to directly deploy the complete system. It is not necessary to reconstruct the image for each stage of observability. Run commands from the directory containing this Dockerfile.

The common commands of Docker and Kubernetes are valid for macOS, Linux and Windows (PowerShell 7). See the specific blocks of the manual when the syntax depends on the operating system.
