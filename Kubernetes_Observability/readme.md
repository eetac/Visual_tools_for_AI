# Kubernetes i observabilitat d'IA

Aquest manual presenta els conceptes i les eines necessaris per desplegar i monitoritzar aplicacions d'intel·ligència artificial amb Docker, Kubernetes i OpenTelemetry. Els documents segueixen un recorregut des de la creació dels primers Pods fins al desplegament d'un sistema multiagent amb Ollama i la visualització de traces, mètriques i logs a Grafana.

La guia inclou exemples pràctics i instruccions per a macOS, Linux i Windows (PowerShell 7).

## Taula de continguts

1. [Introducció i objectius](./docs/01_introduccio.md)
2. [Docker i Kubernetes: conceptes i instal·lació](./docs/02_docker_kubernetes.md)
3. [Primer Pod, Deployment i Service](./docs/03_pods_deployments_services.md)
4. [Aplicació Python i primer agent d'IA](./docs/04_python_agent.md)
   - [Annex: instal·lació i configuració d'Ollama](./docs/04_annex_installacio_ollama.md)
5. [Arquitectura multiagent distribuïda](./docs/05_multi_agent.md)
6. [OpenTelemetry, Grafana LGTM i traces distribuïdes](./docs/06_opentelemetry_grafana.md)
7. [Mètriques de Kubernetes, recursos, escalat i HPA](./docs/07_kubernetes_monitoring.md)
8. [Loki, logs estructurats i correlació amb Tempo](./docs/08_loki_logging.md)
9. [Monitorització del servidor Ollama i de les inferències](./docs/09_ollama_monitoring.md)
10. [Proves de rendiment i resultats](./docs/10_proves_rendiment.md)
11. [Execució completa, aturada i resolució de problemes](./docs/11_execucio_i_resolucio_problemes.md)
12. [Documentació de referència](./docs/12_conclusions.md)

## Exemples pràctics

- [Exemple 1: API Python](./code/src/01-python-demo/)
- [Exemple 2: Agent d'IA amb Ollama](./code/src/02-agent-demo/)
- [Exemple 3: Sistema multiagent i observabilitat](./code/src/03-multi-agent-observability/)

Cada exemple inclou el codi Python, les dependències, el Dockerfile i els fitxers YAML necessaris per al desplegament.

Per executar directament el sistema multiagent complet, consultar l'[apartat 11](./docs/11_execucio_i_resolucio_problemes.md#111-executar-directament-lexemple-3).

## Material complementari

- [Consultes TraceQL, PromQL i LogQL](./code/snippets/)
- [Dashboards de Grafana preparats per importar](./code/src/03-multi-agent-observability/dashboards/)
- [Captures i diagrames de la pràctica](./docs/img/)
