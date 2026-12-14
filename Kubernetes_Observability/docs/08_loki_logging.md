# 8. Loki, logs estructurats i correlació amb Tempo

En aquest apartat veurem com consultar els logs dels agents des de Grafana, detectar errors i relacionar els missatges amb les traces de cada petició.

## 8.1. Recopilació de logs amb OpenTelemetry

Inicialment podem consultar els logs de cada agent des de la terminal:

```bash
kubectl logs deployment/supervisor-agent --tail=30
kubectl logs deployment/flight-agent --tail=30
kubectl logs deployment/weather-agent --tail=30
```

Amb Loki podem consultar els logs de tots els agents des d'un mateix lloc, aplicar filtres i recuperar registres de peticions anteriors.

Els agents escriuen els logs i el Collector d'OpenTelemetry, desplegat mitjançant `k8s/otel-k8s-logs.yaml`, els recull dels fitxers dels Pods i els envia a Loki a través de Grafana LGTM.

```mermaid
flowchart LR
    A[Agents de Kubernetes] --> B[Fitxers de logs dels Pods]
    B --> C[OpenTelemetry Collector]
    C -->|OTLP HTTP| D[Grafana LGTM]
    D --> E[Loki]
    E --> F[Grafana]
```

### Adaptació al runtime de Kubernetes

El repositori inclou un únic fitxer, `k8s/otel-k8s-logs.yaml`. Abans de desplegar-lo, comprovar el runtime del node (la mateixa ordre per a macOS, Linux i Windows):

```bash
kubectl get nodes -o wide
```

Consultar la columna `CONTAINER-RUNTIME`:

- **Docker (`docker://`):** si els logs de `/var/log/pods` enllacen a `/var/lib/docker/containers`, mantenir el YAML tal com està. És la configuració provada durant la pràctica.
- **containerd (`containerd://`):** si els logs es troben directament a `/var/log/pods`, sense necessitar el directori de Docker, eliminar els dos blocs següents del mateix YAML.

A `volumeMounts`, eliminar:

```yaml
- name: varlibdockercontainers
  mountPath: /var/lib/docker/containers
  readOnly: true
```

A `volumes`, eliminar:

```yaml
- name: varlibdockercontainers
  hostPath:
    path: /var/lib/docker/containers
    type: Directory
```

Aquesta adaptació depèn del runtime i de la ubicació dels logs, no del sistema operatiu. Si els directoris són diferents, cal adaptar els muntatges. La configuració amb containerd no s'ha provat durant la pràctica.

### Desplegament del Collector de logs

Des del directori `code/src/03-multi-agent-observability/`, executar les ordres següents (comunes a macOS, Linux i Windows):

```bash
kubectl apply -f k8s/otel-k8s-logs.yaml --dry-run=server
kubectl apply -f k8s/otel-k8s-logs.yaml
kubectl rollout status daemonset/otel-k8s-logs -n kube-system
kubectl logs daemonset/otel-k8s-logs -n kube-system --tail=30
```

El Collector comença a recollir els nous logs. Generar una petició al supervisor i comprovar que apareixen a Loki, tal com es mostra a l'apartat següent.

Si apareix `Failed to open file`, revisar els directoris muntats al YAML i els permisos. Si es modifica la configuració del Collector, aplicar el YAML i reiniciar-lo:

```bash
kubectl rollout restart daemonset/otel-k8s-logs -n kube-system
```

Aquesta configuració és per a un entorn local. En producció cal revisar els permisos d'accés als logs del node.

## 8.2. Primeres consultes LogQL

LogQL és el llenguatge de consulta de Loki. A Grafana, entrar a **Explore → Loki → Code**, seleccionar **Last 5 minutes** i provar les consultes següents.

**Consultar els logs dels tres agents:**

```logql
{service_name=~"supervisor-agent|flight-agent|weather-agent"}
```

**Excloure els missatges de comprovació de salut:**

```logql
{service_name=~".+-agent"} != "GET /health"
```

**Consultar només els logs del supervisor:**

```logql
{service_name="supervisor-agent"}
```

**Buscar els missatges de delegació del supervisor:**

```logql
{service_name="supervisor-agent"} |= "Delegando"
```

Aquestes consultes només filtren els resultats que es mostren, no eliminen els logs emmagatzemats.

## 8.3. Logs estructurats en JSON

Per facilitar les cerques, el tercer exemple utilitza `app/logging_config.py` per generar logs en format JSON. Cada registre pot incloure l'agent, el tipus d'esdeveniment, el missatge, la durada i el Trace ID de la petició.

Per exemple:

```json
{
  "timestamp": "2026-12-04T09:45:46.079Z",
  "level": "INFO",
  "service_name": "flight-agent",
  "pod_name": "flight-agent-xxxxx",
  "event": "llm_completed",
  "message": "Llamada al LLM completada",
  "trace_id": "2260668da7163197ea9b804543a76030",
  "span_id": "a403eb621af0c4e5",
  "duration_ms": 2162.82,
  "input_tokens": 404
}
```

El Trace ID permet relacionar els logs amb les traces de Tempo. El Span ID identifica l'operació concreta dins de la traça. Els logs no inclouen el prompt ni la resposta completa del model, tot i que poden registrar arguments de les eines.

Els principals esdeveniments són:

| Esdeveniments                                                                 | Significat                       |
| ----------------------------------------------------------------------------- | -------------------------------- |
| `request_started` / `request_completed` / `request_failed`                    | Peticions.                       |
| `agent_delegation` / `agent_delegation_completed` / `agent_delegation_failed` | Delegacions del supervisor.      |
| `llm_started` / `llm_completed` / `llm_failed`                                | Crides al model.                 |
| `tool_started` / `tool_completed` / `tool_failed`                             | Execució de les eines.           |
| `flight_time_calculated`                                                      | Càlcul del temps de vol.         |
| `simulated_weather_lookup`                                                    | Consulta meteorològica simulada. |

Amb `| json` podem consultar els camps del registre i amb `| __error__=""` descartem de la consulta els missatges que no s'han pogut interpretar com a JSON.

**Consultar els esdeveniments de l'aplicació:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | event!=""
```

**Consultar les crides al model completades:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
```

**Consultar els errors:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | level=~"ERROR|CRITICAL"
```

**Consultar els logs d'una petició concreta:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | trace_id="2260668da7163197ea9b804543a76030"
```

Substituir el Trace ID pel de la petició que es vol analitzar i seleccionar l'interval de temps corresponent.

## 8.4. Correlació Loki → Tempo

Podem passar directament d'un log a la traça de la petició per veure el recorregut complet pels agents.

A Grafana, entrar a **Connections → Data sources → Loki → Derived fields**. Si ja existeix un camp `trace_id`, editar-lo en lloc de duplicar-lo.

| Camp          | Valor                                  |
| ------------- | -------------------------------------- |
| Name          | TraceID                                |
| Type          | Regex in log line (o Regex)            |
| Regex         | `"trace_id"\s*:\s*"([a-fA-F0-9]{32})"` |
| Internal link | Activat                                |
| Data source   | Tempo                                  |
| Query         | `${__value.raw}`                       |
| URL Label     | View trace in Tempo                    |

Prémer **Save & test**. A Explore → Loki, obrir un log en JSON i clicar **View trace in Tempo**. Grafana utilitza el Trace ID del log per obrir la traça corresponent.

## 8.5. Correlació Tempo → Loki

També podem fer el recorregut invers: obrir una traça i consultar tots els logs associats a la petició.

Entrar a **Connections → Data sources → Tempo → Trace to logs** i configurar:

| Camp                  | Valor                        |
| --------------------- | ---------------------------- |
| Data source           | Loki                         |
| Span start time shift | -5s                          |
| Span end time shift   | 5s                           |
| Tags                  | service.name as service_name |
| Filter by trace ID    | Desactivat                   |
| Filter by span ID     | Desactivat                   |
| Use custom query      | Activat                      |

Al camp **Query**, enganxar:

```logql
{service_name=~".+-agent"} | json | __error__="" | trace_id="${__trace.traceId}"
```

Prémer **Save & test**. A Explore → Tempo, obrir una traça i clicar **Related logs** des del span principal del supervisor. Es mostraran els logs dels tres agents associats al mateix Trace ID.

La figura següent mostra la correlació entre Loki i Tempo. A l'esquerra es poden veure els logs de la petició i, a la dreta, la traça corresponent.

![Correlació entre Loki i Tempo.](img/correlacio.png)

En aquesta prova, la traça té una durada de 20.2 s, conté 24 spans i hi participen els tres agents. Mitjançant el Trace ID es poden consultar els 32 logs associats a la mateixa petició.

La configuració de les dues correlacions es fa una sola vegada a Grafana i no forma part del JSON del dashboard.

## 8.6. Dashboard 3 — Multi-Agent Kubernetes Logging

Aquest dashboard permet veure l'activitat dels agents, detectar errors i consultar els logs d'una petició concreta.

Es pot importar directament el [JSON del dashboard de 9 panells](../code/src/03-multi-agent-observability/dashboards/Multi-Agent%20Kubernetes%20Logging.json) o crear-lo seguint els passos següents.

### Configuració del dashboard

Crear un dashboard anomenat `Multi-Agent Kubernetes Logging`, amb Loki com a font de dades i un interval de **Last 15 minutes**. A Dashboard settings → Variables, afegir:

| Name    | Tipus                             | Opcions / valor                                                             |
| ------- | --------------------------------- | --------------------------------------------------------------------------- |
| Agent   | Custom, Multi-value i Include All | `supervisor-agent,flight-agent,weather-agent`. Custom all value: `.+-agent` |
| Level   | Custom, Multi-value i Include All | `DEBUG,INFO,WARNING,ERROR,CRITICAL`. Custom all value: `.+`                 |
| TraceId | Text box                          | Label: Trace ID. valor inicial buit.                                        |

Després de crear o importar el dashboard, seleccionar **All** a Agent i Level i introduir un Trace ID recent. Agent filtra els panells que depenen de l'agent, Level filtra Application Logs i TraceId permet consultar una petició concreta.

### Panells i consultes LogQL

Si s'ha importat el JSON, no cal crear els panells de nou. Per construir-los manualment, seleccionar Loki → Code. Utilitzar Instant per als Stats i el Bar gauge, i Range per a les gràfiques temporals i els logs.

**1. Total Application Logs**

Nombre total de logs de l’aplicació.

Configuració: Stat, enter, blau.

```logql
sum(
  count_over_time(
    {service_name=~"${Agent:regex}"}
    | json
    | __error__=""
    | event!=""
    [$__range]
  )
) or vector(0)
```

**2. Error Logs**

Nombre de logs amb errors.

Configuració: Stat, enter, verd a zero i vermell a partir d’1.

```logql
sum(
  count_over_time(
    {service_name=~"${Agent:regex}"}
    | json
    | __error__=""
    | event!=""
    | level=~"ERROR|CRITICAL"
    [$__range]
  )
) or vector(0)
```

**3. Completed Requests**

Peticions completades pel supervisor, sense comptar les peticions internes dels especialistes.

Configuració: Stat, verd.

```logql
sum(
  count_over_time(
    {service_name="supervisor-agent"}
    | json
    | __error__=""
    | event="request_completed"
    [$__range]
  )
) or vector(0)
```

**4. Log Volume by Agent**

Nombre de logs de cada agent durant el minut anterior a cada punt.

Configuració: Time series, Bars, Stack series: Normal, llegenda `{{service_name}}`.

```logql
sum by (service_name) (
  count_over_time(
    {service_name=~"${Agent:regex}"}
    | json
    | __error__=""
    | event!=""
    [1m]
  )
)
```

**5. Events by Agent**

Nombre de peticions, crides al model, eines i delegacions completades per cada agent.

Configuració: Bar gauge, horitzontal, Gradient, blau, mínim 0, decimals 0, llegenda `{{agent_event}}`.

```logql
sum by (agent_event) (
  count_over_time(
    {service_name=~"${Agent:regex}"}
    | json
    | __error__=""
    | event=~"request_completed|llm_completed|tool_completed|agent_delegation_completed"
    | label_format agent_event=`{{if eq .service_name "supervisor-agent"}}Supervisor{{else if eq .service_name "flight-agent"}}Flight{{else if eq .service_name "weather-agent"}}Weather{{else}}{{.service_name}}{{end}} - {{if eq .event "request_completed"}}Requests{{else if eq .event "llm_completed"}}LLM calls{{else if eq .event "tool_completed"}}Tools{{else if eq .event "agent_delegation_completed"}}Delegations{{end}}`
    [$__range]
  )
)
```

**6. Agent Delegations**

Missatges de les delegacions del supervisor.

Configuració: Logs.

```logql
{service_name="supervisor-agent"}
| json
| __error__=""
| event=~"agent_delegation.*"
| line_format "{{.message}}"
```

**7. Application Logs**

Logs de l’aplicació filtrats per agent i nivell.

Configuració: Logs.

```logql
{service_name=~"${Agent:regex}"}
| json
| __error__=""
| event!=""
| level=~"${Level:regex}"
| line_format "{{.service_name}} | {{.message}}"
```

**8. Error Details**

Detall dels missatges d’error.

Configuració: Logs.

```logql
{service_name=~"${Agent:regex}"}
| json
| __error__=""
| event!=""
| level=~"ERROR|CRITICAL"
```

**9. Logs for Selected Trace**

Tots els logs associats al Trace ID seleccionat.

Configuració: Logs.

```logql
{service_name=~".+-agent"}
| json
| __error__=""
| trace_id!=""
| trace_id="$TraceId"
```

Als quatre panells de logs, activar Show time, Wrap lines i Enable log details. Seleccionar Deduplication None. Ordenar els logs del més recent al més antic, excepte Logs for Selected Trace, que s'ordena del més antic al més recent per seguir l'execució. Error Details i Logs for Selected Trace mantenen el JSON complet per poder consultar-ne els camps i obrir la traça.

### Comprovar el dashboard

![Dashboard de logs amb una petició completada i zero errors.](img/logging.png)

![Detall dels panells de delegacions, logs i traça seleccionada.](img/logging2.png)

En aquesta prova es van obtenir 32 logs, zero errors i una petició completada.

Provar els filtres Agent i Level i introduir el Trace ID d'una petició. Si no hi ha errors, és normal que Error Details mostri No data. En acabar, tornar a seleccionar All, guardar el dashboard i exportar-lo amb el nom `Multi-Agent Kubernetes Logging.json`.
