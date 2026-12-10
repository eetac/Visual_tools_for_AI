# 6. OpenTelemetry, Grafana LGTM i traces distribuïdes

## 6.1. Els tres pilars de l'observabilitat

L'observabilitat permet comprendre l'estat intern d'un sistema a partir de la informació que genera. No n'hi ha prou amb saber si una API retorna HTTP 200, ens interessa saber quines operacions s'han executat, quant han trigat, quins recursos han consumit i quins errors s'han produït.

| Senyal    | Informació                                                   | Exemple en aquesta pràctica                                   |
| --------- | ------------------------------------------------------------ | ------------------------------------------------------------- |
| Traces    | Seqüència i relació temporal entre operacions d'una petició. | POST /chat → llm.chat → delegació HTTP → agent especialitzat. |
| Mètriques | Mesures numèriques al llarg del temps.                       | CPU, memòria, nombre de rèpliques, durada d'inferència.       |
| Logs      | Registres d'esdeveniments concrets.                          | Inici d'una crida al LLM, resposta d'un agent o error.        |

OpenTelemetry (OTel) és un estàndard i un conjunt d'eines per instrumentar aplicacions i transportar telemetria. No és una base de dades ni una interfície de visualització. L'SDK s'integra en el programa Python. El Collector rep, processa i exporta dades a altres sistemes. OTLP és el protocol emprat per enviar la telemetria. En aquesta pràctica es fa servir OTLP sobre HTTP al port 4318.

Grafana LGTM agrupa en un contenidor les eines necessàries per a un entorn local d'observabilitat: Loki, Grafana, Tempo i Prometheus, juntament amb un receptor OpenTelemetry. Permet començar sense desplegar individualment tots aquests components.

## 6.2. Instal·lació de Grafana LGTM

Amb Docker Desktop actiu, crear el contenidor una sola vegada. La comanda següent és una configuració local reproduïble amb un volum persistent. Si el contenidor ja existeix, no s'ha de recrear perquè podria canviar la configuració i les dades que s'han desat.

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

Els ports 4317 i 4318 permeten rebre OTLP per gRPC i HTTP respectivament. Només s'utilitza HTTP en els exemples del projecte. El port 3000 correspon a la interfície web. Si un port ja està ocupat, revisar quin procés l'utilitza abans d'aturar-lo.

```bash
docker ps
docker logs grafana-lgtm --tail=30
```

Accedir a http://localhost:3000. Segons la versió d'LGTM, la interfície ja inclou les fonts de dades Prometheus, Tempo i Loki.

## 6.3. Instrumentació de les traces dels agents

El fitxer `app/telemetry.py` configura un `TracerProvider`, un `BatchSpanProcessor` i un exportador OTLP HTTP. Cada procés rep una identitat definida per `service.name`, `service.instance.id`, `k8s.pod.name` i `agent.role`. FastAPIInstrumentor genera spans de les peticions HTTP entrants. S'exclouen /health, /docs, /openapi.json i /redoc per evitar que les sondes i la documentació generin traces innecessàries.

Una traça representa l'execució distribuïda d'una petició. El Trace ID identifica tota l'execució (32 caràcters hexadecimals) i cada Span ID identifica una operació (16 caràcters). Un span té nom, durada, atributs, estat i, si escau, un pare.

El middleware `trace_model()` envolta cada crida al LLM amb un span `llm.chat`, registra el proveïdor, el model i els tokens que retorna LangChain. El middleware `trace_tool()` envolta l'execució de les eines amb spans `tool.<nom>`. Quan es produeix una excepció o una eina retorna un error estructurat, es pot registrar el problema i marcar l'operació com a errònia. No cal modificar cada eina per instrumentar totes les crides al model.

El supervisor crea spans de tipus client HTTP (`http.delegate.flight` i `http.delegate.weather`). Abans d'enviar la petició, `inject(headers)` insereix el context W3C Trace Context a les capçaleres HTTP. FastAPIInstrumentor extreu aquest context quan el servei especialitzat rep la petició. D'aquesta manera els spans dels tres Pods formen part d'una mateixa traça, en lloc de tres traces independents.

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

Es tracta d'un esquema simplificat: la instrumentació HTTP també pot generar spans interns de recepció i enviament. L'ordre real i el nombre d'operacions s'han de comprovar a Tempo. Els atributs de tokens utilitzats en els dashboards són `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` i `agent.usage.total_tokens`. Només es registren si el model retorna aquesta informació.

Els agents envien les traces a `http://host.docker.internal:4318/v1/traces`. El tercer exemple també envia mètriques d'inferència a `/v1/metrics`, que s'estudien a l'apartat 9.4. La configuració de mostreig és ALWAYS_ON en aquesta demostració. En un entorn de producció caldria valorar el cost i la política de mostreig.

## 6.4. Consultar traces a Grafana

Generar una petició conjunta des de Swagger. Copiar el `trace_id` de la resposta. Entrar a Grafana → Explore → Tempo. Seleccionar Trace ID, enganxar l'identificador i executar la consulta. La vista mostra la durada total, els serveis implicats i la jerarquia dels spans. Es pot desplegar cada span per veure els atributs, els tokens i la durada.

Per buscar totes les peticions del supervisor, seleccionar el mode TraceQL:

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

Per buscar les crides al model:

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" }
```

## 6.5. Dashboard 1: Multi-Agent Kubernetes Observability

Es pot importar directament el [JSON original](../code/src/03-multi-agent-observability/dashboards/Multi-Agent%20Kubernetes%20Observability.json) amb els 12 panells, o seguir els passos següents per construir-lo manualment.

Crear un dashboard a Dashboards → New → New dashboard. Anomenar-lo `Multi-Agent Kubernetes Observability`, seleccionar Tempo com a font de dades dels panells i un interval inicial de 5 o 15 minuts. Per als indicadors agregats de TraceQL Metrics seleccionar el tipus de consulta Instant. Per a la taula de traces, el mode de cerca TraceQL. Per als panells de traça seleccionada, el tipus Trace ID.

| Panell                                      | Visualització / informació               |
| ------------------------------------------- | ---------------------------------------- |
| Total Requests                              | Stat: peticions HTTP al supervisor.      |
| Average Response Time                       | Stat: durada mitjana de POST /chat.      |
| LLM calls                                   | Stat: crides al model dels tres agents.  |
| Total Tokens / Input Tokens / Output Tokens | Tres Stats: volum de tokens.             |
| Average Response Time by Agent              | Bar gauge: latència HTTP per servei.     |
| Tokens by Agent                             | Bar gauge: tokens per servei.            |
| Tool Executions                             | Bar gauge: execucions de cada eina.      |
| Request Traces                              | Taula: Trace ID, inici, servei i durada. |
| Agent Execution Graph                       | Node graph de la traça seleccionada.     |
| Selected Trace                              | Vista de la traça amb els seus spans.    |

Crear una variable de tipus Text box amb Name `TraceId`, Label `Selected Trace` i valor inicial buit. Als panells Agent Execution Graph i Selected Trace utilitzar `${TraceId}` com a identificador. Al node graph, el JSON original utilitza el filtre següent amb Keep hierarchy activat i Span pruning desactivat. Això permet filtrar la visualització sense eliminar les traces originals.

```traceql
{ span:name !~ ".*http receive|.*http send" }
```

La transformació Filter fields by name conserva els camps de la traça (`Trace traceID`, `Trace spanID`, `Trace parentSpanID`, `Trace operationName`, `Trace serviceName`, `Trace duration`, etc.) i els del graf (`id`, `title`, `subtitle`, `target`, `source`), però no els camps estadístics del graf. La disposició és Layered. El panell Selected Trace utilitza la visualització Traces, sense aquest filtre. A Request Traces, la transformació Organize fields amaga el camp `nested`.

Per crear enllaços des de la taula de traces, afegir un Data link al camp Trace ID que apunti al mateix dashboard amb la variable `var-TraceId` i el valor de la cel·la (`${__value.raw}`). Es pot conservar l'interval temporal amb les variables de temps de Grafana. El UID i l'URL depenen del dashboard importat. Cal revisar-los. L'enllaç personalitzat exportat és:

```text
/d/ad46jzj/multi-agent-kubernetes-observability?from=${__from}&to=${__to}&timezone=browser&var-TraceId=${__value.raw}
```

Si el UID canvia en importar el dashboard, cal substituir `ad46jzj` pel UID nou. Els enllaços a Tempo també permeten obrir directament la traça a Explore.

Les consultes següents provenen del JSON exportat del dashboard. Les durades s'han de configurar amb la unitat adequada a la resposta de Tempo. El resultat del dashboard original es mostra en segons. Per als tokens i recomptes s'utilitzen enters sense unitat. Els sis Stats exportats tenen Graph mode Area i Last (not null), els tres Bar gauges són horitzontals amb Display mode Basic.

**Request Traces**

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

**Tool Executions**

```traceql
{ span:name =~ "tool[.].*" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | count_over_time() by (span:name)
```

**Total Requests**

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" } | count_over_time()
```

**Average Response Time**

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" } | avg_over_time(span:duration)
```

**LLM calls**

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | count_over_time()
```

**Total Tokens**

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.agent.usage.total_tokens)
```

**Input Tokens**

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.gen_ai.usage.input_tokens)
```

**Output Tokens**

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.gen_ai.usage.output_tokens)
```

**Tokens by Agent**

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.agent.usage.total_tokens) by (resource.service.name)
```

**Average Response Time by Agent**

```traceql
{ span:name = "POST /chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | avg_over_time(span:duration) by (resource.service.name)
```

El fitxer `Multi-Agent Kubernetes Observability.json` disponible a `dashboards/` permet importar la configuració original en comptes de crear tots els panells manualment. En importar-lo, seleccionar o verificar la font de dades Tempo i revisar els Data links. Les consultes TraceQL Metrics requereixen que la instància de Tempo admeti aquesta funcionalitat.

![Dashboard de traces, tokens i eines.](img/observabilitat.png)

En aquesta captura s'observa una petició de 19,09 s, sis crides al LLM i 3.812 tokens (3.370 d'entrada i 442 de sortida). Les quatre eines s'han executat una vegada. El temps del supervisor inclou les operacions dels especialistes: no s'han de sumar les durades dels tres serveis com si fossin independents.
