# 5. Arquitectura multiagent distribuïda

## 5.1. Separació de responsabilitats

El següent pas consisteix a dividir l'aplicació en tres agents que s'executen en Pods independents. El Supervisor Agent rep la petició de l'usuari i decideix a quins especialistes ha de delegar. El Flight Agent calcula temps de vol. El Weather Agent consulta una taula meteorològica simulada. Cada agent té un Deployment i un Service propis, però tots fan servir la mateixa imatge Docker i el mateix servidor Ollama.

| Agent            | Mòdul Python       | Eines                               |
| ---------------- | ------------------ | ----------------------------------- |
| Supervisor Agent | app/supervisor.py  | ask_flight_agent, ask_weather_agent |
| Flight Agent     | app/specialized.py | calculate_flight_time               |
| Weather Agent    | app/specialized.py | get_weather                         |

`specialized.py` és compartit pels dos agents especialitzats. La variable `AGENT_ROLE` permet seleccionar les instruccions del sistema i les eines corresponents. El supervisor utilitza `urllib.request` per enviar les delegacions per HTTP a `http://flight-agent:8000/chat` i `http://weather-agent:8000/chat`. Aquests noms es resolen a través del DNS intern de Kubernetes. No es fa un port-forward entre els agents.

### Arquitectura del sistema

La figura següent mostra l'arquitectura completa del sistema
multiagent, els Pods i Services desplegats a Kubernetes, els
ports de comunicació i la connexió amb el servidor local
d'Ollama.

També es representa la infraestructura d'observabilitat,
basada en OpenTelemetry, Prometheus, Tempo, Loki i Grafana,
que es desenvolupa detalladament en els apartats posteriors.

<p align="center">
  <img src="img/arquitectura_multiagent_kubernetes.svg" width="100%">
</p>

Cada agent escolta al port 8000 dins del clúster. Els ports
8001, 8002 i 8003 permeten accedir als agents des del sistema
host mitjançant port-forward, mentre que les comunicacions
entre agents es realitzen directament a través dels Services
de Kubernetes.

El supervisor no calcula directament el temps de vol ni genera dades meteorològiques, sinó que utilitza les eines de delegació. En els especialistes, el LLM interpreta les dades de la petició i selecciona l'eina Python. En el cas de la meteorologia, `get_weather` consulta un diccionari local amb valors ficticis per a LEBL, LEMD i LFPG. Un ICAO desconegut retorna un error estructurat. Els resultats de les eines es tracten com a dades i el supervisor ha d'indicar que la meteorologia no és real.

## 5.2. Fitxers i desplegament

Al directori `code/src/03-multi-agent-observability/` es troben els fitxers del tercer exemple. A partir d'aquest punt es treballa amb el mateix projecte. Primer es despleguen els tres agents, després s'estudien les traces, les mètriques de Kubernetes, els logs i el rendiment d'Ollama. El codi ja incorpora la instrumentació de totes aquestes etapes. Cada apartat explica la configuració i les comprovacions corresponents, sense exigir imatges intermèdies. Abans de construir i desplegar el sistema, preparar Grafana LGTM seguint l'[apartat 6.2](06_opentelemetry_grafana.md#62-installació-de-grafana-lgtm) i tornar aquí.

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
│   ├── otel-k8s-logs-containerd.yaml
│   └── flight-agent-hpa.yaml
├── dashboards/
├── Dockerfile
├── requirements.txt
├── requirements-host.txt
├── benchmark_ollama.py
└── ollama_monitor.py
```

`main.py` i `agent.py` es conserven com a punt d'entrada i codi de l'agent individual, reutilitzats de l'exemple 2. No es desplega l'agent individual amb els manifests del tercer exemple. El Dockerfile arrenca `main.py` per defecte, però els manifests multiagent substitueixen l'ordre d'arrencada per Uvicorn amb el mòdul `app.specialized:app` o `app.supervisor:app`. `telemetry.py` centralitza la instrumentació i `logging_config.py` defineix el format dels logs.

Les dependències de la versió final són:

```text
fastapi>=0.115.12,<1
uvicorn>=0.34.2,<1
langchain>=1,<2
langgraph>=1,<2
langchain-ollama>=1,<2
opentelemetry-sdk>=1.30,<2
opentelemetry-exporter-otlp-proto-http>=1.30,<2
opentelemetry-instrumentation-fastapi>=0.51b0,<1
```

En cas d'incompatibilitat, cal comprovar les versions instal·lades dins de la imatge. El monitor d'Ollama utilitza les mateixes dependències d'OpenTelemetry, però s'executa en un entorn virtual del sistema host. A Linux i Windows el monitor utilitza també psutil, declarat a requirements-host.txt.

Si la terminal encara és a `code/src/02-agent-demo/`, executar `cd ../../..` per tornar a l'arrel `Kubernetes_Observability/`. Des d'aquesta arrel, entrar al directori de l'exemple 3 i construir-ne la imatge:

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

Les imatges tenen `imagePullPolicy: Never`, de manera que Kubernetes utilitza la imatge local construïda. Els tres contenidors tenen el nom `api`, escolten al port 8000 i disposen d'un Service de tipus ClusterIP.

## 5.3. Proves individuals i prova conjunta

Es poden provar els especialistes de forma independent en terminals separades:

```bash
kubectl port-forward service/flight-agent 8001:8000
# En una altra terminal:
kubectl port-forward service/weather-agent 8002:8000
# En una altra terminal:
kubectl port-forward service/supervisor-agent 8003:8000
```

Obrir http://localhost:8001/docs, http://localhost:8002/docs i http://localhost:8003/docs. Si algun port està ocupat, aturar el port-forward anterior o utilitzar un port local lliure. Per a la prova final només és necessari el port 8003.

| Servei     | Petició POST /chat                                                                     | Resultat esperat                                     |
| ---------- | -------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Flight     | Calcula el tiempo de vuelo para 480 NM a 320 nudos.                                    | 90 minuts.                                           |
| Weather    | Consulta la meteorología de LEBL.                                                      | Barcelona: 21 °C, 12 kt, cel serè (dades simulades). |
| Supervisor | Calcula el tiempo de vuelo para 480 NM a 320 nudos y consulta la meteorología de LEBL. | Combinació dels dos resultats i avís de simulació.   |

També es pot escriure per terminal cada petició.

**macOS i Linux (zsh/bash)**

```bash
curl -sS -X POST http://localhost:8003/chat \
  -H 'Content-Type: application/json' \
  -d '{"mensaje":"Calcula el tiempo de vuelo para 480 NM a 320 nudos y consulta la meteorología de LEBL."}' \
  | python3 -m json.tool
```

**Windows (PowerShell 7)**

```powershell
$body = @{
  mensaje = 'Calcula el tiempo de vuelo para 480 NM a 320 nudos y consulta la meteorología de LEBL.'
} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8003/chat -Method Post `
  -ContentType 'application/json; charset=utf-8' -Body $body |
  ConvertTo-Json -Depth 20
```

La resposta de la versió final conté `trace_id`, `agente`, `respuesta`, `modelo`, `pod`, `delegaciones` i `datos_meteorologicos_simulados`. Les delegacions inclouen el nom de l'eina del supervisor, l'estat `ok`, l'agent, el Pod que ha atès la petició i les eines especialitzades. El Trace ID és compartit pels tres serveis i permet relacionar la resposta amb Grafana.

En una execució habitual de la petició conjunta, cadascun dels tres agents fa dues crides al LLM: la primera permet decidir les eines necessàries i la segona generar la resposta després de rebre els seus resultats. S'observen sis crides al LLM, dues delegacions i quatre execucions d'eines (dues del supervisor i una de cada especialista). No és un nombre fix per a qualsevol pregunta: depèn del comportament de l'agent.
