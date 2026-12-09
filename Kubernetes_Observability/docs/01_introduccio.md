# 1. Introducció

Aquest manual presenta el desplegament i la monitorització d'una aplicació d'intel·ligència artificial basada en agents mitjançant Docker, Kubernetes i OpenTelemetry. L'objectiu és entendre com es passa d'una aplicació Python local a un sistema distribuït amb diversos serveis, com es comuniquen entre ells i com es pot observar el seu funcionament intern.

La pràctica comença amb un contenidor senzill i un Pod de Kubernetes. A continuació, es desplega una API bàsica, s'hi incorpora un model de llenguatge local amb Ollama i es divideix l'aplicació en tres agents. Finalment, s'afegeixen traces, mètriques i logs, es comproven l'escalat i l'autorecuperació de Kubernetes i s'estudia el rendiment del servidor d'inferència. Les dades es visualitzen mitjançant 4 dashboards de Grafana.

Els exemples utilitzen LangChain i LangGraph per executar agents amb eines. No es tracta d'un sistema de planificació aeronàutica real, els càlculs són educatius i les dades meteorològiques són simulades. No es necessita una API Key per executar el model local.

## 1.1. Eines utilitzades a la pràctica

La ruta de treball és la carpeta `Kubernetes_Observability` del repositori. Per obtenir-la, si encara no es disposa del repositori, executar (els tres sistemes):

```bash
git clone https://github.com/eetac/Visual_tools_for_AI.git
cd Visual_tools_for_AI/Kubernetes_Observability
```

Les eines utilitzades durant tota la pràctica són les següents:

| Eina                  | Funció a la pràctica                                                 |
| --------------------- | -------------------------------------------------------------------- |
| Docker Desktop        | Construcció i execució de les imatges de contenidor i clúster local. |
| Kubernetes / kubectl  | Desplegament, comunicació, rèpliques i gestió dels Pods.             |
| FastAPI / Uvicorn     | API HTTP de cada agent i interfície Swagger.                         |
| LangChain / LangGraph | Execució dels agents, selecció d'eines i gestió del flux d'execució. |
| Ollama                | Servidor local d'inferència dels models de llenguatge.               |
| OpenTelemetry         | Instrumentació, recopilació i exportació de telemetria.              |
| Tempo                 | Emmagatzematge i consulta de traces distribuïdes amb TraceQL.        |
| Prometheus            | Emmagatzematge i consulta de mètriques amb PromQL.                   |
| Loki                  | Emmagatzematge i consulta de logs amb LogQL.                         |
| Grafana               | Exploració, correlació i visualització de les tres fonts de dades.   |
| Metrics Server        | Mètriques de recursos per a `kubectl top` i l'HPA.                   |

El material s'organitza en tres exemples consecutius. Cada exemple disposa del seu Dockerfile, dependències i manifests. La numeració identifica els exemples didàctics, no les revisions internes del desenvolupament.

| Exemple                                | Directori dins d'code/src/                                                 | Imatge Docker              | Apartats |
| -------------------------------------- | -------------------------------------------------------------------------- | -------------------------- | -------- |
| 1. API Python                          | [01-python-demo/](../code/src/01-python-demo/)                             | `agente-demo:python`       | 4.1      |
| 2. Agent amb Ollama                    | [02-agent-demo/](../code/src/02-agent-demo/)                               | `agente-demo:single-agent` | 4.2      |
| 3. Sistema multiagent i observabilitat | [03-multi-agent-observability/](../code/src/03-multi-agent-observability/) | `agente-demo:multi-agent`  | 5–10     |

Els apartats 2 i 3 preparen l'entorn i introdueixen Kubernetes amb Nginx. Després, els exemples 1 i 2 permeten entendre l'API i el funcionament d'un agent abans de desplegar l'exemple 3. Aquest tercer exemple ja conté tota la instrumentació Python, els apartats 6–9 expliquen progressivament com funciona, com es despleguen els Collectors i com es construeixen els dashboards. No cal reconstruir una imatge per a cada apartat. Per executar directament el sistema complet, seguir l'apartat 11.

Cal executar els comandaments de cada exemple des del directori corresponent, on es troba el `Dockerfile`. Les rutes `code/src/...` dels comandaments són relatives a l’arrel `Kubernetes_Observability/`, no a la carpeta `docs/`. La pràctica original s’ha validat en macOS, les variants de Linux i Windows (PowerShell 7) són adaptacions que no s’han validat de cap a cap en aquests sistemes.
