# Dashboards de Grafana

Aquesta carpeta conté els quatre exports originals de la pràctica, de Grafana 13.3.0 (`dashboard.grafana.app/v2`). No s'han modificat els fitxers JSON.

| Dashboard                                                                             | Font de dades | Panells | Configuració al manual                                      |
| ------------------------------------------------------------------------------------- | ------------- | ------: | ----------------------------------------------------------- |
| [Multi-Agent Kubernetes Observability](Multi-Agent%20Kubernetes%20Observability.json) | Tempo         |      12 | [Apartat 6.5](../../../../docs/06_opentelemetry_grafana.md) |
| [Kubernetes Infrastructure Monitoring](Kubernetes%20Infrastructure%20Monitoring.json) | Prometheus    |      10 | [Apartat 7.4](../../../../docs/07_kubernetes_monitoring.md) |
| [Multi-Agent Kubernetes Logging](Multi-Agent%20Kubernetes%20Logging.json)             | Loki          |       9 | [Apartat 8.6](../../../../docs/08_loki_logging.md)          |
| [Ollama Performance Monitoring](Ollama%20Performance%20Monitoring.json)               | Prometheus    |      13 | [Apartat 9.5](../../../../docs/09_ollama_monitoring.md)     |

Importar-los des de Grafana → Dashboards → New → Import, i verificar les fonts de dades. Si la versió instal·lada no admet el format d'exportació, cal utilitzar una versió compatible o obtenir una exportació en format clàssic. Consultar [l'apartat 11](../../../../docs/11_execucio_i_resolucio_problemes.md) per als passos d'importació i els filtres inicials recomanats.

Els JSON no inclouen les dades històriques ni la configuració de les fonts de dades. La correlació Loki–Tempo s'ha de configurar segons [l'apartat 8](../../../../docs/08_loki_logging.md). Revisar també l'enllaç de la taula Request Traces si canvia el UID del dashboard.
