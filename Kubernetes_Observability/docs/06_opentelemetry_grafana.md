# 6. OpenTelemetry, Grafana LGTM and distributed traces

## 6.1. The three pillars of observability

Observability allows us to understand what happens inside the application: what operations are executed, how long they take, what resources they consume, and whether errors occur.

| Signal    | What does it allow us to see?                 | Example                                           |
| --------- | ------------------------------------- | ------------------------------------------------- |
| Traces    | The path of a request.          | Calls to the LLM and delegations between agents.         |
| Metrics | Performance and resource consumption. | CPU, memory, replicas and inference time.     |
| Logs      | The events that occur.  | Starting a request, running a tool or encountering an error. |

**OpenTelemetry (OTel)** allows this data to be collected and sent. The SDK is integrated into the Python code and the Collector receives the data and distributes it. In this practice we use the OTLP over HTTP protocol (port 4318).

**Grafana LGTM** groups the following tools in a single Docker container:

| Tool       | Function                                       |
| ---------- | -------------------------------------------- |
| Tempo      | Store and query traces.             |
| Prometheus | Store and query metrics.          |
| Loki       | Store and query logs.               |
| Grafana    | View data through dashboards. |

The container also includes a OpenTelemetry Collector. So you don't need to install each tool separately.

## 6.2. Installation of Grafana LGTM

With Docker Desktop running, create the LGTM container. Just run the appropriate operating system commands.

**macOS and Linux (zsh/bash)**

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

| Port | Function                                                          |
| ---- | --------------------------------------------------------------- |
| 3000 | Grafana web interface.                                      |
| 4317 | Receiving OTLP data over gRPC (not used in the examples). |
| 4318 | Receiving OTLP data over HTTP.                                |

Volume `grafana-lgtm-data` allows data to be preserved between reboots. This configuration is for local practice, telemetry ports should not be exposed to untrusted networks.

If the container already exists, there is no need to re-create it. Run `docker start grafana-lgtm` if stopped.

Check it works (all operating systems):

```bash
docker ps
docker logs grafana-lgtm --tail=30
```

Open [http://localhost:3000](http://localhost:3000) and check that data sources Tempo, Prometheus and Loki are available.

## 6.3. Instrumenting agent traces

File `app/telemetry.py` embeds OpenTelemetry in agents. Allows logging of HTTP requests, model calls, executed tools, and delegations between agents, along with duration and possible errors.

A **trace** represents the entire execution of a request. It is made up of **spans**, which represent the individual operations. The **Trace ID** identifies the complete request and the **Span ID** identifies each of the operations.

In our example:

- `trace_model()` records calls to the LLM (`llm.chat`), duration and available tokens.
- `trace_tool()` records the execution of the tools (`tool.<nom>`).
- Supervisor delegations HTTP are registered as `http.delegate.flight` and `http.delegate.weather`.

When the supervisor queries the other agents, it also sends trace information to them via the HTTP headers. Thus, the operations of the three agents share the same Trace ID and can be consulted together in Tempo.

Simplified example of the hierarchy of a joint request:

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

The order and number of spans may vary according to the request. Agents send traces to `http://host.docker.internal:4318/v1/traces`. Inference metrics are studied in Section 9.4.

## 6.4. Consult traces in Grafana

1. Send joint request from [Swagger](http://localhost:8003/docs).
2. Copy the `trace_id` that appears in the response.
3. In Grafana, enter Explore → Tempo.
4. Select Trace ID, paste the ID and run the query.

The complete trace will be displayed, with the agents involved, the duration and the spans of each operation. By expanding a span, its attributes and, when available, the tokens used can be consulted.

We can also search for traces with **TraceQL**, the query language of Tempo.

**View supervisor requests:**

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

**Check the calls to the LLM of the three agents:**

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" }
```

## 6.5. Dashboard 1: Multi-Agent Kubernetes Observability

This dashboard allows you to see the requests, response times, tokens, tools executed and the route of each request through the agents.

The original [JSON 12-panel ](../code/src/03-multi-agent-observability/dashboards/Multi-Agent%20Kubernetes%20Observability.json) can be imported or created manually in Dashboards → New → New dashboard.

### General settings

- Name: `Multi-Agent Kubernetes Observability`.
- Data source: Tempo.
- Initial interval: Last 5 minutes or Last 15 minutes.
- Query Type: Instant for aggregated metrics (TraceQL Metrics), TraceQL for trace table and Trace ID for both selected trace panels.

Create in Dashboard settings → Variables a variable of type Text box with Name `TraceId`, Label `Selected Trace` and empty initial value. This variable allows you to select the request we want to analyze.

### Dashboard panels

**1. Total Requests — Stat**

Number of requests received by the supervisor.

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" } | count_over_time()
```

**2. Average Response Time — Stat**

Average supervisor response time (seconds).

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" } | avg_over_time(span:duration)
```

**3. LLM calls — Stat**

Number of calls to the model for the three agents.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | count_over_time()
```

**4. Total Tokens — Stat**

Total number of tokens used.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.agent.usage.total_tokens)
```

**5. Input Tokens — Stat**

Number of tokens sent to the model.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.gen_ai.usage.input_tokens)
```

**6. Output Tokens — Stat**

Number of tokens generated by the model.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.gen_ai.usage.output_tokens)
```

**7. Average Response Time by Agent — Bar gauge**

Average response time HTTP of each agent (seconds).

```traceql
{ span:name = "POST /chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | avg_over_time(span:duration) by (resource.service.name)
```

**8. Tokens by Agent — Bar gauge**

Allows you to compare the token consumption of the three agents.

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | sum_over_time(span.agent.usage.total_tokens) by (resource.service.name)
```

**9. Tool Executions — Bar gauge**

Number of times each tool was run.

```traceql
{ span:name =~ "tool[.].*" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" } | count_over_time() by (span:name)
```

In the first six panels, select Last (not null) and Graph mode Area. On the three Bar gauges, select horizontal orientation and Display mode Basic. Display counts and tokens as integers and durations with the appropriate time unit (based on the original export).

**10. Request Traces — Table**

Show supervisor requests with Trace ID, start time, service and duration.

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

With the Organize fields transformation you can hide the field `nested`.

To select a trace by clicking on its identifier, add a Data link to the Trace ID field. The original link is:

```text
/d/ad46jzj/multi-agent-kubernetes-observability?from=${__from}&to=${__to}&timezone=browser&var-TraceId=${__value.raw}
```

If the dashboard has a different UID, replace `ad46jzj` with its UID. This updates the `TraceId` variable and the next two panels.

**11. Agent Execution Graph — Node graph**

Graphically represents the operations of the selected request. Select Trace ID and enter `${TraceId}`. To avoid showing internal spans of HTTP, apply the following filter:

```traceql
{ span:name !~ ".*http receive|.*http send" }
```

Enable Keep hierarchy, disable Span pruning and select the Layered layout. The Filter fields by name transformation of the original JSON preserves the trace fields and those required for the graph; it can be reused by importing the dashboard.

**12. Selected Trace — Traces**

Shows the complete trace as a timeline. Select Trace ID and enter `${TraceId}`, without the previous filter. Allows you to see the duration and attributes of the spans.

Aggregate queries require a version of Tempo compatible with TraceQL Metrics. If importing the original JSON, check the Tempo data source and that the table links work.

### Result

![Traces, Tokens and Tools Dashboard.](img/observability.png)

In this test we see a request of 20.20 s, 6 calls to the LLM and 3803 tokens (3363 input and 440 output). All four tools have been run once.

Supervisor time already includes specialist operations. Therefore, the durations of the three agents should not be added together to calculate the total response time.
