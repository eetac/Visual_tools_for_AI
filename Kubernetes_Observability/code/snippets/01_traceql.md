# TraceQL — Distributed traces

[Manual index](../../readme.md) · [Supplementary material](../../readme.md#supplementary-material)

Queries taken from the indicated sections of the manual. Variables in Grafana (such as `$__range` or `${Agent:regex}`) are interpreted within Grafana. You need to replace them if they run outside the dashboard. Queries with test identifiers must be adapted to the trace to be analyzed.

## 6.4. Consult traces in Grafana

[Explanation and configuration](../../docs/06_opentelemetry_grafana.md#64-consult-traces-in-grafana)

To search all supervisor requests, select TraceQL mode:

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

To find calls to the model:

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" }
```

## 6.5. Dashboard 1 — Multi-Agent Kubernetes Observability

[Explanation and configuration](../../docs/06_opentelemetry_grafana.md#65-dashboard-1-multi-agent-kubernetes-observability)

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

**Agent Execution Graph — spans filter**

```traceql
{ span:name !~ ".*http receive|.*http send" }
```

For the Agent Execution Graph and Selected Trace panels, select the query type Trace ID (not TraceQL) and enter `${TraceId}`. The above filter is only configured on the graph.
