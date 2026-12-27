# LogQL — Logs and correlation

[Manual index](../../readme.md) · [Supplementary material](../../readme.md#supplementary-material)

Queries taken from the indicated sections of the manual. Variables in Grafana (such as `$__range` or `${Agent:regex}`) are interpreted within Grafana. You need to replace them if they run outside the dashboard. Queries with test identifiers must be adapted to the trace to be analyzed.

## 8.2. First LogQL queries

[Explanation and configuration](../../docs/08_loki_logging.md#82-first-logql-queries)

Enter Grafana → Explore → Loki → Code, select Last 5 minutes and run:

```logql
{service_name=~"supervisor-agent|flight-agent|weather-agent"}
```

Health checks can be excluded without modifying the stored logs:

```logql
{service_name=~".+-agent"} != "GET /health"
```

Search can be limited to an agent, a specific Pod, or a message fragment:

```logql
{service_name="supervisor-agent"}
```

Query 4

```logql
{service_name="supervisor-agent"} |= "Delegando"
```

## 8.3. Structured JSON logs

[Explanation and configuration](../../docs/08_loki_logging.md#83-structured-json-logs)

Query 5

```logql
{service_name=~".+-agent"}
| json | __error__="" | event!=""
```

Query 6

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
```

Query 7

```logql
{service_name=~".+-agent"}
| json | __error__="" | level=~"ERROR|CRITICAL"
```

Query 8

```logql
{service_name=~".+-agent"}
| json | __error__="" | trace_id="2260668da7163197ea9b804543a76030"
```

## 8.5. Correlation Tempo → Loki

[Explanation and configuration](../../docs/08_loki_logging.md#85-correlation-tempo--loki)

In the Query field, paste verbatim:

```logql
{service_name=~".+-agent"} | json | __error__="" | trace_id="${__trace.traceId}"
```

## 8.6. Dashboard 3 — Multi-Agent Kubernetes Logging

[Explanation and configuration](../../docs/08_loki_logging.md#86-dashboard-3--multi-agent-kubernetes-logging)

**1. Total Application Logs — Stat, integer, blue**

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

**2. Error Logs — Stat, green to zero and red from 1**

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

**3. Completed Requests — Stat, green**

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

**4. Log Volume by Agent — Time series, bars, stacked Normal, legend {{service_name}}**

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

Query 14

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

## 10.3. Consult the results by Trace ID

[Explanation and configuration](../../docs/10_performance_tests.md#103-consult-the-results-by-trace-id)

Query 19

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
```

To compare the times of individual calls, the output can be abbreviated:

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
| line_format "{{.service_name}} | Load: {{.load_duration_ms}} ms | Prompt: {{.prompt_eval_duration_ms}} ms | Generation: {{.eval_duration_ms}} ms | Speed: {{.generation_tokens_per_second}} tok/s"
```
