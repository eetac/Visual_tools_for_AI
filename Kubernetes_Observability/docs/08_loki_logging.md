# 8. Loki, logs estructurats i correlació amb Tempo

## 8.1. Recopilació de logs amb OpenTelemetry

Inicialment es poden consultar els logs dels contenidors amb kubectl:

```bash
kubectl logs deployment/supervisor-agent --tail=30
kubectl logs deployment/flight-agent --tail=30
kubectl logs deployment/weather-agent --tail=30
```

Això és útil per fer diagnòstics immediats però no centralitza els logs ni facilita consultar diverses rèpliques i execucions històriques. Loki permet emmagatzemar i recuperar els registres a través d'una mateixa font de dades. En lloc d'enviar-los directament des de Python a Loki, els agents escriuen a stdout i un Collector els recull del sistema de fitxers dels nodes. Això evita duplicar l'enviament de logs.

El manifest `k8s/otel-k8s-logs.yaml` conté un ConfigMap i un DaemonSet. El receptor `filelog` llegeix els logs dels tres agents sota `/var/log/pods/default_*-agent-*`, amb patrons específics per a cada servei. `start_at: end` comença a llegir els nous registres. No garanteix recuperar els logs antics en el primer desplegament. L'operador container interpreta el format de logs del runtime i extreu metadades Kubernetes. Un transformador assigna `service.name` a partir del nom del Pod. El batch agrupa i l'exportador OTLP HTTP envia les dades a LGTM.

Si surt l'error `Failed to open file ... no such file or directory`: els fitxers de `/var/log/pods` son enllaços a fitxers del runtime Docker que no eren accessibles des del Collector. Es soluciona muntant també `/var/lib/docker/containers` en mode només lectura. Aquest és el fragment rellevant del `otel-k8s-logs.yaml`:

```yaml
volumeMounts:
  - name: config
    mountPath: /conf
    readOnly: true
  - name: varlogpods
    mountPath: /var/log/pods
    readOnly: true
  - name: varlibdockercontainers
    mountPath: /var/lib/docker/containers
    readOnly: true
```

Els volums corresponents es defineixen amb ConfigMap i hostPath. El Collector s'executa amb UID 0 per poder accedir als fitxers de logs dels contenidors.

Per comprovar el runtime del node, executar la mateixa ordre a macOS, Linux o Windows:

```bash
kubectl get nodes -o wide
```

Consultar la columna `CONTAINER-RUNTIME`.

### Desplegament del Collector de logs

Des del directori `code/src/03-multi-agent-observability/`, un cop comprovat el runtime i adaptat el manifest si és necessari, executar les ordres següents (comunes a macOS, Linux i Windows):

```bash
kubectl apply -f k8s/otel-k8s-logs.yaml --dry-run=server
kubectl apply -f k8s/otel-k8s-logs.yaml
```

El dry-run comprova que el servidor de Kubernetes accepta el manifest, però no garanteix que els directoris del node siguin accessibles ni que els logs arribin a Loki. Per això, després del desplegament, cal verificar l'estat del DaemonSet i els logs del Collector:

```bash
kubectl rollout status daemonset/otel-k8s-logs -n kube-system
kubectl logs daemonset/otel-k8s-logs -n kube-system --tail=30
```

Els missatges `Started watching file` i `log records` indiquen que el receptor està llegint fitxers. El missatge informatiu sobre prefixes OTTL és una normalització de sintaxi del transformador, no necessàriament un error. Cal comprovar igualment que les dades arriben a Loki. Si es modifica només un ConfigMap, reiniciar el Collector corresponent perquè llegeixi la nova configuració (executant al terminal `kubectl rollout restart daemonset/otel-k8s-logs -n kube-system`).

## 8.2. Primeres consultes LogQL

Entrar a Grafana → Explore → Loki → Code, seleccionar Last 5 minutes i executar:

```logql
{service_name=~"supervisor-agent|flight-agent|weather-agent"}
```

Es poden excloure els health checks sense modificar els logs emmagatzemats:

```logql
{service_name=~".+-agent"} != "GET /health"
```

Es pot limitar la cerca a un agent, a un Pod concret o a un fragment del missatge:

```logql
{service_name="supervisor-agent"}
```

```logql
{service_name="supervisor-agent"} |= "Delegando"
```

Els selectors entre claus filtren les etiquetes de Loki, els operadors de pipeline filtren o transformen el contingut. Per consultar un Pod concret es pot afegir `k8s_pod_name` al selector si aquesta etiqueta està disponible, o filtrar el camp extret segons la configuració d'Loki.

## 8.3. Logs estructurats en JSON

En els exemples inicials, els logs són missatges de text. Per facilitar la consulta, el tercer exemple incorpora `app/logging_config.py`, que proporciona un format comú en JSON. Els agents registren esdeveniments amb la funció `log_event()`. S'incorpora el Trace ID i el Span ID del context actiu d'OpenTelemetry, sense generar identificadors independents.

Un exemple simplificat de format seria el següent:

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

Els identificadors, els temps i els camps varien segons l'esdeveniment. El timestamp és UTC, Grafana pot mostrar-lo en hora local. Els nous logs no inclouen deliberadament el prompt ni la resposta completa del model, tot i que alguns arguments de les eines es registren per explicar l'execució.

| Esdeveniments                                                           | Significat                            |
| ----------------------------------------------------------------------- | ------------------------------------- |
| request_started / request_completed / request_failed                    | Inici, final o fallada de la petició. |
| agent_delegation / agent_delegation_completed / agent_delegation_failed | Delegació del supervisor i resultat.  |
| llm_started / llm_completed / llm_failed                                | Crida al model i resultat.            |
| tool_started / tool_completed / tool_failed                             | Execució d'una eina i resultat.       |
| flight_time_calculated                                                  | Càlcul del temps de vol.              |
| simulated_weather_lookup                                                | Consulta meteorològica simulada.      |

Amb els logs en JSON, `| json` extreu els camps i `| __error__=""` exclou les línies que no s'han pogut interpretar. Això permet eliminar els missatges d'Uvicorn que no són JSON estructurat sense perdre'ls a Loki.

```logql
{service_name=~".+-agent"}
| json | __error__="" | event!=""
```

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
```

```logql
{service_name=~".+-agent"}
| json | __error__="" | level=~"ERROR|CRITICAL"
```

```logql
{service_name=~".+-agent"}
| json | __error__="" | trace_id="2260668da7163197ea9b804543a76030"
```

El Trace ID de l'última consulta s'ha de substituir pel de la petició actual i triar un interval temporal que inclogui la petició.

## 8.4. Correlació Loki → Tempo

Grafana permet obrir una traça a partir d'un log i consultar els logs associats a una traça. Es configura una sola vegada a Connections → Data sources → Loki, a l'apartat Derived fields. Si ja hi ha un camp `trace_id` configurat per defecte amb Type Label, editar-lo en lloc de duplicar-lo. Els identificadors de la pràctica formen part del cos JSON del log.

| Camp          | Valor                                  |
| ------------- | -------------------------------------- |
| Name          | TraceID                                |
| Type          | Regex in log line (o Regex)            |
| Regex         | `"trace_id"\s*:\s*"([a-fA-F0-9]{32})"` |
| Internal link | Activat                                |
| Data source   | Tempo                                  |
| Query         | `${__value.raw}`                       |
| URL Label     | View trace in Tempo                    |

La regex captura els 32 caràcters hexadecimals del camp trace_id. La variable de Grafana substitueix automàticament el valor capturat a la consulta de Tempo. Clicar Save & test. A Explore → Loki, consultar els logs JSON, desplegar-ne un i clicar View trace in Tempo. Es mostra la traça completa associada.

![Correlació Loki → Tempo: log i traça amb el mateix identificador.](img/correlacio.png)

En la captura de dalt es pot veure que la traça tenia una durada de 19.55 s, 24 spans i 3 serveis. Els logs mostren dues delegacions completades sense fallades.

## 8.5. Correlació Tempo → Loki

A Connections → Data sources → Tempo, obrir Trace to logs. La consulta predeterminada d'LGTM cercava `trace_id` com a camp sense interpretar el JSON i limitava els resultats al servei seleccionat. Es substitueix per una consulta que recupera els registres dels 3 agents.

| Camp                  | Valor                        |
| --------------------- | ---------------------------- |
| Data source           | Loki                         |
| Span start time shift | -5s                          |
| Span end time shift   | 5s                           |
| Tags                  | service.name as service_name |
| Filter by trace ID    | Desactivat                   |
| Filter by span ID     | Desactivat                   |
| Use custom query      | Activat                      |

Al camp Query, enganxar literalment:

```logql
{service_name=~".+-agent"} | json | __error__="" | trace_id="${__trace.traceId}"
```

La consulta filtra explícitament el Trace ID i no necessita els filtres automàtics. Els desplaçaments de temps han d'incloure la unitat `s`, sinó surt error de validació. Clicar Save & test. A Explore → Tempo, obrir una traça i prémer Related logs, preferentment des del span principal del supervisor per abastar tota la petició. La consulta s'omple automàticament amb l'identificador de la traça.

![Correlació Tempo → Loki: 32 registres filtrats automàticament.](img/correlacio-inversa.png)

Els enllaços entre les fonts de dades formen part de la configuració de Grafana, no del JSON dels dashboards.

## 8.6. Dashboard 3 — Multi-Agent Kubernetes Logging

Importar el [JSON original de 9 panells](../code/src/03-multi-agent-observability/dashboards/Multi-Agent%20Kubernetes%20Logging.json) o crear un dashboard anomenat `Multi-Agent Kubernetes Logging` amb Loki com a font de dades i interval de 15 minuts. Crear les variables següents a Dashboard settings → Variables:

| Name    | Tipus                             | Opcions / valor                                                         |
| ------- | --------------------------------- | ----------------------------------------------------------------------- |
| Agent   | Custom, Multi-value i Include All | supervisor-agent,flight-agent,weather-agent. Custom all value: .+-agent |
| Level   | Custom, Multi-value i Include All | DEBUG,INFO,WARNING,ERROR,CRITICAL. Custom all value: .+                 |
| TraceId | Text box                          | Label: Trace ID, valor inicial buit o identificador de prova.           |

Seleccionar All a Agent i Level. El JSON original conserva les seleccions `supervisor-agent`, `DEBUG` i un Trace ID de prova antic, cal actualitzar aquests valors després d’importar-lo. Agent filtra els panells dependents dels agents, Level només filtra Application Logs. Els panells específics del supervisor i el de traça completa són independents d'aquests filtres. En crear panells, seleccionar Loki → Code. Les consultes agregades utilitzen Instant i els logs utilitzen Range.

**1. Total Application Logs — Stat, enter, blau**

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

**2. Error Logs — Stat, verd a zero i vermell a partir d'1**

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

**3. Completed Requests — Stat, verd**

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

Només es compten les peticions completades del supervisor, no les peticions internes dels especialistes.

**4. Log Volume by Agent — Time series, bars, apilat Normal, llegenda {{service_name}}**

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

Cada punt compta els registres del minut anterior. Si els punts se solapen, no s'han de sumar totes les barres per obtenir el total de logs. És preferible anomenar el panell Log Volume by Agent (1 min) per fer explícita la finestra.

**5. Events by Agent — Bar gauge, horitzontal, Gradient, color blau únic**

Es va simplificar la consulta per mostrar només els esdeveniments de finalització, evitant duplicar visualment els d'inici. La plantilla `label_format` canvia els noms mostrats, no els registres emmagatzemats. Llegenda `{{agent_event}}`, mínim 0 i decimals 0.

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

**6. Agent Delegations — Logs**

```logql
{service_name="supervisor-agent"}
| json
| __error__=""
| event=~"agent_delegation.*"
| line_format "{{.message}}"
```

**7. Application Logs — Logs**

```logql
{service_name=~"${Agent:regex}"}
| json
| __error__=""
| event!=""
| level=~"${Level:regex}"
| line_format "{{.service_name}} | {{.message}}"
```

**8. Error Details — Logs**

```logql
{service_name=~"${Agent:regex}"}
| json
| __error__=""
| event!=""
| level=~"ERROR|CRITICAL"
```

**9. Logs for Selected Trace — Logs**

```logql
{service_name=~".+-agent"}
| json
| __error__=""
| trace_id!=""
| trace_id="$TraceId"
```

Als quatre panells de logs, activar Show time, Wrap lines i Enable log details, desactivar Show labels si es vol una visualització més compacta i seleccionar Deduplication None. Ordenar els tres primers de més recent a més antic i el panell de traça seleccionada de més antic a més recent. Els dos últims mantenen el JSON complet perquè es puguin consultar els camps i utilitzar la regex de correlació. En els panells amb `line_format`, el cos visible és abreujat, el log original es conserva a Loki.

![Dashboard de logs amb una petició completada i zero errors.](img/logging.png)

![Detall dels panells de delegacions, logs i traça seleccionada.](img/logging-detall.png)

En la prova de la figura es van obtenir 32 logs, zero errors i una petició completada.

Comprovar els filtres seleccionant un sol agent, el nivell INFO o ERROR i el Trace ID d'una petició recent. Si no hi ha errors, Error Details pot mostrar No data. Si es tria DEBUG però els logs són INFO, Application Logs també pot mostrar No data. En acabar, tornar a All, guardar el dashboard i exportar-lo en format JSON amb el nom `Multi-Agent Kubernetes Logging.json`.
