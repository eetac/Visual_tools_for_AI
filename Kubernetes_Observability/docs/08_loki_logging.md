# 8. Loki, structured logs and correlation with Tempo

In this section we will see how to check the logs of the agents from Grafana, detect errors and relate the messages to the traces of each request.

## 8.1. Collection of logs with OpenTelemetry

Initially we can consult the logs of each agent from the terminal:

```bash
kubectl logs deployment/supervisor-agent --tail=30
kubectl logs deployment/flight-agent --tail=30
kubectl logs deployment/weather-agent --tail=30
```

With Loki we can consult the logs of all the agents from the same place, apply filters and retrieve records of previous requests.

Agents write logs and OpenTelemetry's Collector, deployed via `k8s/otel-k8s-logs.yaml`, collects them from Pods's files and sends them to Loki via Grafana LGTM.

```mermaid
flowchart LR
    A[Agents of Kubernetes] --> B[Pods log files]
    B --> C[OpenTelemetry Collector]
    C -->|OTLP HTTP| D[Grafana LGTM]
    D --> E[Loki]
    E --> F[Grafana]
```

### Adaptation to Kubernetes runtime

The repository includes a single file, `k8s/otel-k8s-logs.yaml`. Before deploying it, check the runtime of the node (same order for macOS, Linux and Windows):

```bash
kubectl get nodes -o wide
```

Consult column `CONTAINER-RUNTIME`:

- **Docker (`docker://`):** if `/var/log/pods` logs link to `/var/lib/docker/containers`, keep YAML as is. This is the configuration tested during practice.
- **containerd (`containerd://`):** if the logs are directly in `/var/log/pods`, without needing the directory of Docker, remove the following two blocks from YAML itself.

In `volumeMounts`, delete:

```yaml
- name: varlibdockercontainers
  mountPath: /var/lib/docker/containers
  readOnly: true
```

In `volumes`, delete:

```yaml
- name: varlibdockercontainers
  hostPath:
    path: /var/lib/docker/containers
    type: Directory
```

This adaptation depends on the runtime and the location of the logs, not the operating system. If the directories are different, you need to adapt the mounts. Configuration with containerd has not been tested in practice.

### Deploying the logs Collector

From the `code/src/03-multi-agent-observability/` directory, run the following commands (common to macOS, Linux, and Windows):

```bash
kubectl apply -f k8s/otel-k8s-logs.yaml --dry-run=server
kubectl apply -f k8s/otel-k8s-logs.yaml
kubectl rollout status daemonset/otel-k8s-logs -n kube-system
kubectl logs daemonset/otel-k8s-logs -n kube-system --tail=30
```

Collector starts collecting new logs. Generate a request to the supervisor and check that they appear in Loki, as shown in the next section.

If `Failed to open file` appears, check the directories mounted on YAML and the permissions. If the Collector configuration is changed, apply the YAML and restart:

```bash
kubectl rollout restart daemonset/otel-k8s-logs -n kube-system
```

This setting is for a local environment. In production you need to review the access permissions to the node logs.

## 8.2. First LogQL queries

LogQL is the query language of Loki. In Grafana, go to **Explore → Loki → Code**, select **Last 5 minutes** and try the following queries.

**Check the logs of the three agents:**

```logql
{service_name=~"supervisor-agent|flight-agent|weather-agent"}
```

**Exclude health check messages:**

```logql
{service_name=~".+-agent"} != "GET /health"
```

**View supervisor logs only:**

```logql
{service_name="supervisor-agent"}
```

**Search Supervisor Delegation Messages:**

```logql
{service_name="supervisor-agent"} |= "Delegando"
```

These queries only filter the displayed results, they do not remove the stored logs.

## 8.3. Structured JSON logs

To make searches easier, the third example uses `app/logging_config.py` to generate logs in JSON format. Each record can include the agent, event type, message, duration, and Trace ID of the request.

For example:

```json
{
  "timestamp": "2026-12-04T09:45:46.079Z",
  "level": "INFO",
  "service_name": "flight-agent",
  "pod_name": "flight-agent-xxxxx",
  "event": "llm_completed",
  "message": "LLM call completed",
  "trace_id": "2260668da7163197ea9b804543a76030",
  "span_id": "a403eb621af0c4e5",
  "duration_ms": 2162.82,
  "input_tokens": 404
}
```

The Trace ID allows you to relate the logs to the traces of Tempo. The Span ID identifies the particular operation within the trace. Logs do not include the prompt or the full response from the model, although they may log tool arguments.

The main events are:

| Events                                                                 | Meaning                       |
| ----------------------------------------------------------------------------- | -------------------------------- |
| `request_started` / `request_completed` / `request_failed`                    | Petitions.                       |
| `agent_delegation` / `agent_delegation_completed` / `agent_delegation_failed` | Supervisor delegations.      |
| `llm_started` / `llm_completed` / `llm_failed`                                | You call the model.                 |
| `tool_started` / `tool_completed` / `tool_failed`                             | Running the tools.           |
| `flight_time_calculated`                                                      | Flight time calculation.         |
| `simulated_weather_lookup`                                                    | Simulated weather query. |

With `| json` we can query the log fields and with `| __error__=""` we discard from the query the messages that could not be interpreted as JSON.

**View Application Events:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | event!=""
```

**View completed model calls:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
```

**Check errors:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | level=~"ERROR|CRITICAL"
```

**Consult the logs of a specific request:**

```logql
{service_name=~".+-agent"}
| json | __error__="" | trace_id="2260668da7163197ea9b804543a76030"
```

Replace the Trace ID with that of the request you want to analyze and select the corresponding time interval.

## 8.4. Correlation Loki → Tempo

We can go directly from a log to the request trace to see the complete route through the agents.

In Grafana, go to **Connections → Data sources → Loki → Derived fields**. If a `trace_id` field already exists, edit it instead of duplicating it.

| Field          | Value                                  |
| ------------- | -------------------------------------- |
| Name          | TraceID                                |
| Type          | Regex in log line (or Regex)            |
| Regex         | `"trace_id"\s*:\s*"([a-fA-F0-9]{32})"` |
| Internal link | Activated                                |
| Data source   | Tempo                                  |
| Query         | `${__value.raw}`                       |
| URL Label     | View trace in Tempo                    |

Press **Save & test**. In Explore → Loki, open a log in JSON and click **View trace in Tempo**. Grafana uses the Trace ID of the log to open the corresponding trace.

## 8.5. Correlation Tempo → Loki

We can also do the reverse route: open a trace and consult all the logs associated with the request.

Enter **Connections → Data sources → Tempo → Trace to logs** and configure:

| Field                  | Value                        |
| --------------------- | ---------------------------- |
| Data source           | Loki                         |
| Span start time shift | -5s                          |
| Span end time shift   | 5s                           |
| Tags                  | service.name as service_name |
| Filter by trace ID    | Disabled                   |
| Filter by span ID     | Disabled                   |
| Use custom query      | Activated                      |

In the **Query** field, paste:

```logql
{service_name=~".+-agent"} | json | __error__="" | trace_id="${__trace.traceId}"
```

Press **Save & test**. In Explore → Tempo, open a trace and click **Related logs** from the main supervisor span. The logs of the three agents associated with the same Trace ID will be displayed.

The figure below shows the correlation between Loki and Tempo. On the left you can see the logs of the request and, on the right, the corresponding trace.

![Correlation between Loki and Tempo.](img/correlation.png)

In this test, the trace has a duration of 20.2 s, contains 24 spans, and involves all three agents. Using the Trace ID, you can consult the 32 logs associated with the same request.

The configuration of the two correlations is done only once in Grafana and is not part of the JSON of the dashboard.

## 8.6. Dashboard 3 — Multi-Agent Kubernetes Logging

This dashboard allows you to see the activity of the agents, detect errors and consult the logs of a specific request.

The [JSON of the 9-panel ](../code/src/03-multi-agent-observability/dashboards/Multi-Agent%20Kubernetes%20Logging.json) dashboard can be directly imported or created by following the steps below.

### Dashboard configuration

Create a dashboard called `Multi-Agent Kubernetes Logging`, with Loki as data source and an interval of **Last 15 minutes**. In Dashboard settings → Variables, add:

| Name    | Type                             | Options / value                                                             |
| ------- | --------------------------------- | --------------------------------------------------------------------------- |
| Agent   | Custom, Multi-value and Include All | `supervisor-agent,flight-agent,weather-agent`. Custom all value: `.+-agent` |
| Level   | Custom, Multi-value and Include All | `DEBUG,INFO,WARNING,ERROR,CRITICAL`. Custom all value: `.+`                 |
| TraceId | Text box                          | Label: Trace ID. initial value empty.                                        |

After creating or importing the dashboard, select **All** under Agent and Level and enter a recent Trace ID. Agent filters the panels that depend on the agent, Level filters Application Logs and TraceId allows you to query a specific request.

### Panels and LogQL queries

If the JSON has been imported, there is no need to create the panels again. To build them manually, select Loki → Code. Use Instant for Stats and Bar gauge, and Range for temporary graphs and logs.

**1. Total Application Logs**

Total number of application logs.

Settings: Stat, Integer, Blue.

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

Number of logs with errors.

Configuration: Stat, integer, green to zero and red from 1.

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

Requests completed by supervisor, not counting internal requests from specialists.

Settings: Stat, Green.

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

Number of logs from each agent during the minute before each point.

Configuration: Time series, Bars, Stack series: Normal, legend `{{service_name}}`.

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

Number of requests, model calls, tools, and delegations completed by each agent.

Settings: Bar gauge, horizontal, Gradient, blue, minimum 0, decimals 0, legend `{{agent_event}}`.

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

Messages from supervisor delegations.

Settings: Logs.

```logql
{service_name="supervisor-agent"}
| json
| __error__=""
| event=~"agent_delegation.*"
| line_format "{{.message}}"
```

**7. Application Logs**

Application logs filtered by agent and level.

Settings: Logs.

```logql
{service_name=~"${Agent:regex}"}
| json
| __error__=""
| event!=""
| level=~"${Level:regex}"
| line_format "{{.service_name}} | {{.message}}"
```

**8. Error Details**

Detail of error messages.

Settings: Logs.

```logql
{service_name=~"${Agent:regex}"}
| json
| __error__=""
| event!=""
| level=~"ERROR|CRITICAL"
```

**9. Logs for Selected Trace**

All logs associated with the selected Trace ID.

Settings: Logs.

```logql
{service_name=~".+-agent"}
| json
| __error__=""
| trace_id!=""
| trace_id="$TraceId"
```

In the four log panels, activate Show time, Wrap lines and Enable log details. Select Deduplication None. Sort logs from newest to oldest, except Logs for Selected Trace, which is sorted from oldest to newest to track execution. Error Details and Logs for Selected Trace keep the JSON complete so you can query its fields and open the trace.

### Check the dashboard

![Log dashboard with a completed request and zero errors.](img/logging.png)

![Detail of delegation panels, logs and selected trace.](img/logging2.png)

This test yielded 32 logs, zero errors, and one completed request.

Test the Agent and Level filters and enter the Trace ID of a request. If there are no errors, it is normal for Error Details to show No date. When finished, select All again, save the dashboard and export it with the name `Multi-Agent Kubernetes Logging.json`.
