# TraceQL — Traces distribuïdes

[Índex del manual](../../README.md) · [Índex de consultes](README.md)

Consultes extretes dels apartats indicats del manual. Les variables de Grafana (com `$__range` o `${Agent:regex}`) s’interpreten dins de Grafana. Cal substituir-les si s’executen fora del dashboard. Les consultes amb identificadors de prova s’han d’adaptar a la traça que es vulgui analitzar.

## 6.4. Consultar traces a Grafana

[Explicació i configuració](../../docs/06_opentelemetry_grafana.md#64-consultar-traces-a-grafana)

Per buscar totes les peticions del supervisor, seleccionar el mode TraceQL:

```traceql
{ resource.service.name = "supervisor-agent" && span:name = "POST /chat" }
```

Per buscar les crides al model:

```traceql
{ span:name = "llm.chat" && resource.service.name =~ "supervisor-agent|flight-agent|weather-agent" }
```

## 6.5. Dashboard 1 — Multi-Agent Kubernetes Observability

[Explicació i configuració](../../docs/06_opentelemetry_grafana.md#65-dashboard-1--multi-agent-kubernetes-observability)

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

**Agent Execution Graph — filtre de spans**

```traceql
{ span:name !~ ".*http receive|.*http send" }
```

Per als panells Agent Execution Graph i Selected Trace, seleccionar el tipus de consulta Trace ID (no TraceQL) i introduir `${TraceId}`. El filtre anterior només es configura al graf.
