# 6. OpenTelemetry, Grafana LGTM i traces distribuïdes

## 6.1. Els tres pilars de l'observabilitat

L'observabilitat ens permet entendre què passa dins de l'aplicació: quines operacions s'executen, quant triguen, quins recursos consumeixen i si es produeixen errors.

| Senyal    | Què ens permet veure?                 | Exemple                                           |
| --------- | ------------------------------------- | ------------------------------------------------- |
| Traces    | El recorregut d'una petició.          | Crides al LLM i delegacions entre agents.         |
| Mètriques | El rendiment i el consum de recursos. | CPU, memòria, rèpliques i temps d'inferència.     |
| Logs      | Els esdeveniments que es produeixen.  | Inici d'una petició, execució d'una eina o error. |

**OpenTelemetry (OTel)** permet recopilar i enviar aquestes dades. L'SDK s'integra al codi Python i el Collector rep les dades i les distribueix. En aquesta pràctica utilitzem el protocol OTLP sobre HTTP (port 4318).

**Grafana LGTM** agrupa en un únic contenidor Docker les eines següents:

| Eina       | Funció                                       |
| ---------- | -------------------------------------------- |
| Tempo      | Emmagatzemar i consultar traces.             |
| Prometheus | Emmagatzemar i consultar mètriques.          |
| Loki       | Emmagatzemar i consultar logs.               |
| Grafana    | Visualitzar les dades mitjançant dashboards. |

El contenidor també inclou un OpenTelemetry Collector. Així no cal instal·lar cada eina per separat.

## 6.2. Instal·lació de Grafana LGTM

Amb Docker Desktop en funcionament, crear el contenidor LGTM. Només cal executar les ordres del sistema operatiu corresponent.

**macOS i Linux (zsh/bash)**

```bash
docker run -d --name grafana-lgtm \
  -p 127.0.0.1:3000:3000 \
  -p 4317:4317 -p 4318:4318 \
  -v grafana-lgtm-data:/data \
  grafana/otel-lgtm
```

**Windows (PowerShell 7)**

```powershell
docker run -d --name grafana-lgtm `
  -p 127.0.0.1:3000:3000 `
  -p 4317:4317 -p 4318:4318 `
  -v grafana-lgtm-data:/data `
  grafana/otel-lgtm
```

| Port | Funció                                                          |
| ---- | --------------------------------------------------------------- |
| 3000 | Interfície web de Grafana.                                      |
| 4317 | Recepció de dades OTLP per gRPC (no utilitzat en els exemples). |
| 4318 | Recepció de dades OTLP per HTTP.                                |

El volum `grafana-lgtm-data` permet conservar les dades entre reinicis. Aquesta configuració és per a una pràctica local, no s'han d'exposar els ports de telemetria a xarxes no fiables.

Si el contenidor ja existeix, no cal tornar-lo a crear. Executar `docker start grafana-lgtm` si està aturat.

Comprovar que funciona (tots els sistemes operatius):

```bash
docker ps
docker logs grafana-lgtm --tail=30
```

Obrir [http://localhost:3000](http://localhost:3000) i comprovar que les fonts de dades Tempo, Prometheus i Loki estan disponibles.

## 6.3. Instrumentació de les traces dels agents

El fitxer `app/telemetry.py` incorpora OpenTelemetry als agents. Permet registrar les peticions HTTP, les crides al model, les eines executades i les delegacions entre agents, juntament amb la durada i els possibles errors.

Una **traça** representa tota l'execució d'una petició. Està formada per **spans**, que representen les operacions individuals. El **Trace ID** identifica la petició completa i el **Span ID** identifica cadascuna de les operacions.

En el nostre exemple:

- `trace_model()` registra les crides al LLM (`llm.chat`), la durada i els tokens disponibles.
- `trace_tool()` registra l'execució de les eines (`tool.<nom>`).
- Les delegacions HTTP del supervisor es registren com `http.delegate.flight` i `http.delegate.weather`.

Quan el supervisor consulta els altres agents, els envia també la informació de la traça mitjançant les capçaleres HTTP. Així, les operacions dels tres agents comparteixen el mateix Trace ID i es poden consultar juntes a Tempo.

Exemple simplificat de la jerarquia d'una petició conjunta:

```text
Trace ID compartit
└─ supervisor-agent : POST /chat
   ├─ llm.chat
   ├─ tool.ask_flight_agent
   │  └─ http.delegate.flight
   │     └─ flight-agent : POST /chat
   │        ├─ llm.chat
   │        ├─ tool.calculate_flight_time
   │        └─ llm.chat
   ├─ tool.ask_weather_agent
   │  └─ http.delegate.weather
   │     └─ weather-agent : POST /chat
   │        ├─ llm.chat
   │        ├─ tool.get_weather
   │        └─ llm.chat
   └─ llm.chat
```

L'ordre i el nombre de spans poden variar segons la petició. Els agents envien les traces a `http://host.docker.internal:4318/v1/traces`. Les mètriques d'inferència s'estudien a l'apartat 9.4.

## 6.4. Consultar traces a Grafana

1. Enviar una petició conjunta des de [Swagger](http://localhost:8003/docs).
2. Copiar el `trace_id` que apareix a la resposta.
3. A Grafana, entrar a Explore → Tempo.
4. Seleccionar Trace ID, enganxar l'identificador i executar la consulta.

Es mostrarà la traça completa, amb els agents implicats, la durada i els spans de cada operació. Desplegant un span es poden consultar els seus atributs i, quan estan disponibles, els tokens utilitzats.

També podem buscar traces amb **TraceQL**, el llenguatge de consulta de Tempo.

**Consultar les peticions del supervisor:**

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

**Consultar les crides al LLM dels tres agents:**

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" }
```

## 6.5. Dashboard 1: Multi-Agent Kubernetes Observability

Aquest dashboard permet veure les peticions, els temps de resposta, els tokens, les eines executades i el recorregut de cada petició pels agents.

Es pot importar el [JSON original de 12 panells](../code/src/03-multi-agent-observability/dashboards/Multi-Agent%20Kubernetes%20Observability.json) o crear-lo manualment a Dashboards → New → New dashboard.

### Configuració general

- Nom: `Multi-Agent Kubernetes Observability`.
- Font de dades: Tempo.
- Interval inicial: Last 5 minutes o Last 15 minutes.
- Tipus de consulta: Instant per als indicadors agregats (TraceQL Metrics), TraceQL per a la taula de traces i Trace ID per als dos panells de traça seleccionada.

Crear a Dashboard settings → Variables una variable de tipus Text box amb Name `TraceId`, Label `Selected Trace` i valor inicial buit. Aquesta variable permet seleccionar la petició que volem analitzar.

### Panells del dashboard

**1. Total Requests — Stat**

Nombre de peticions rebudes pel supervisor.

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" } | count_over_time()
```

**2. Average Response Time — Stat**

Temps mitjà de resposta del supervisor (segons).

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" } | avg_over_time(span:duration)
```

**3. LLM calls — Stat**

Nombre de crides al model dels tres agents.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | count_over_time()
```

**4. Total Tokens — Stat**

Nombre total de tokens utilitzats.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.agent.usage.total_tokens)
```

**5. Input Tokens — Stat**

Nombre de tokens enviats al model.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.gen_ai.usage.input_tokens)
```

**6. Output Tokens — Stat**

Nombre de tokens generats pel model.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.gen_ai.usage.output_tokens)
```

**7. Average Response Time by Agent — Bar gauge**

Temps mitjà de resposta HTTP de cada agent (segons).

```traceql
{ span:name = "POST /chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | avg_over_time(span:duration) by (resource.service.name)
```

**8. Tokens by Agent — Bar gauge**

Permet comparar el consum de tokens dels tres agents.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.agent.usage.total_tokens) by (resource.service.name)
```

**9. Tool Executions — Bar gauge**

Nombre de vegades que s'ha executat cada eina.

```traceql
{ span:name =~ "tool[.].*" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | count_over_time() by (span:name)
```

Als sis primers panells, seleccionar Last (not null) i Graph mode Area. Als tres Bar gauges, seleccionar orientació horitzontal i Display mode Basic. Mostrar els recomptes i tokens com a enters i les durades amb la unitat de temps adequada (segons a l'export original).

**10. Request Traces — Table**

Mostra les peticions del supervisor amb el Trace ID, l'hora d'inici, el servei i la durada.

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

Amb la transformació Organize fields es pot amagar el camp `nested`.

Per seleccionar una traça clicant sobre el seu identificador, afegir un Data link al camp Trace ID. L'enllaç original és:

```text
/d/ad46jzj/multi-agent-kubernetes-observability?from=${__from}&to=${__to}&timezone=browser&var-TraceId=${__value.raw}
```

Si el dashboard té un UID diferent, substituir `ad46jzj` pel seu UID. Això actualitza la variable `TraceId` i els dos panells següents.

**11. Agent Execution Graph — Node graph**

Representa gràficament les operacions de la petició seleccionada. Seleccionar Trace ID i introduir `${TraceId}`. Per evitar mostrar spans interns d'HTTP, aplicar el filtre següent:

```traceql
{ span:name !~ ".*http receive|.*http send" }
```

Activar Keep hierarchy, desactivar Span pruning i seleccionar la disposició Layered. La transformació Filter fields by name del JSON original conserva els camps de la traça i els necessaris per al graf; es pot reutilitzar important el dashboard.

**12. Selected Trace — Traces**

Mostra la traça completa en forma de línia temporal. Seleccionar Trace ID i introduir `${TraceId}`, sense el filtre anterior. Permet veure la durada i els atributs dels spans.

Les consultes agregades necessiten una versió de Tempo compatible amb TraceQL Metrics. Si s'importa el JSON original, comprovar la font de dades Tempo i que els enllaços de la taula funcionin.

### Resultat

![Dashboard de traces, tokens i eines.](img/observabilitat.png)

En aquesta prova s'observa una petició de 19,09 s, sis crides al LLM i 3.812 tokens (3.370 d'entrada i 442 de sortida). Les quatre eines s'han executat una vegada.

El temps del supervisor ja inclou les operacions dels especialistes. Per tant, no s'han de sumar les durades dels tres agents per calcular el temps total de resposta.
