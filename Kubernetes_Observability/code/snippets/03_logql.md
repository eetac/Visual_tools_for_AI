# LogQL — Logs i correlació

[Índex del manual](../../README.md) · [Índex de consultes](README.md)

Consultes extretes dels apartats indicats del manual. Les variables de Grafana (com `$__range` o `${Agent:regex}`) s’interpreten dins de Grafana. Cal substituir-les si s’executen fora del dashboard. Les consultes amb identificadors de prova s’han d’adaptar a la traça que es vulgui analitzar.

## 8.2. Primeres consultes LogQL

[Explicació i configuració](../../docs/08_loki_logging.md#82-primeres-consultes-logql)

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

Consulta 4

```logql
{service_name="supervisor-agent"} |= "Delegando"
```

## 8.3. Logs estructurats en JSON

[Explicació i configuració](../../docs/08_loki_logging.md#83-logs-estructurats-en-json)

Consulta 5

```logql
{service_name=~".+-agent"}
| json | __error__="" | event!=""
```

Consulta 6

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
```

Consulta 7

```logql
{service_name=~".+-agent"}
| json | __error__="" | level=~"ERROR|CRITICAL"
```

Consulta 8

```logql
{service_name=~".+-agent"}
| json | __error__="" | trace_id="2260668da7163197ea9b804543a76030"
```

## 8.5. Correlació Tempo → Loki

[Explicació i configuració](../../docs/08_loki_logging.md#85-correlació-tempo--loki)

Al camp Query, enganxar literalment:

```logql
{service_name=~".+-agent"} | json | __error__="" | trace_id="${__trace.traceId}"
```

## 8.6. Dashboard 3 — Multi-Agent Kubernetes Logging

[Explicació i configuració](../../docs/08_loki_logging.md#86-dashboard-3--multi-agent-kubernetes-logging)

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

Consulta 14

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

## 10.3. Consultar els resultats per Trace ID

[Explicació i configuració](../../docs/10_proves_rendiment.md#103-consultar-els-resultats-per-trace-id)

Consulta 19

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
```

Per comparar els temps de les crides individuals, es pot abreujar la sortida:

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
| line_format "{{.service_name}} | Load: {{.load_duration_ms}} ms | Prompt: {{.prompt_eval_duration_ms}} ms | Generation: {{.eval_duration_ms}} ms | Speed: {{.generation_tokens_per_second}} tok/s"
```
