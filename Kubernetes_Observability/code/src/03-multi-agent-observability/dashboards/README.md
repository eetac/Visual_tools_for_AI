# Grafana dashboards

This folder contains the four original practice exports, from Grafana 13.3.0 (`dashboard.grafana.app/v2`). JSON files have not been modified.

| Dashboard                                                                             | Data source | Panels | Configuration in manual                                      |
| ------------------------------------------------------------------------------------- | ------------- | ------: | ----------------------------------------------------------- |
| [Multi-Agent Kubernetes Observability](Multi-Agent%20Kubernetes%20Observability.json) | Tempo         |      12 | [Section 6.5](../../../../docs/06_opentelemetry_grafana.md) |
| [Kubernetes Infrastructure Monitoring](Kubernetes%20Infrastructure%20Monitoring.json) | Prometheus    |      10 | [Section 7.4](../../../../docs/07_kubernetes_monitoring.md) |
| [Multi-Agent Kubernetes Logging](Multi-Agent%20Kubernetes%20Logging.json)             | Loki          |       9 | [Section 8.6](../../../../docs/08_loki_logging.md)          |
| [Ollama Performance Monitoring](Ollama%20Performance%20Monitoring.json)               | Prometheus    |      13 | [Section 9.5](../../../../docs/09_ollama_monitoring.md)     |

Import them from Grafana → Dashboards → New → Import, and verify the data sources. If the installed version does not support the export format, you need to use a supported version or obtain a classic format export. See [section 11](../../../../docs/11_execution_and_troubleshooting.md) for import steps and recommended initial filters.

JSON files do not include historical data or data source settings. The Loki–Tempo correlation must be configured according to [section 8](../../../../docs/08_loki_logging.md). Also review the Request Traces table link if the dashboard UID changes.
