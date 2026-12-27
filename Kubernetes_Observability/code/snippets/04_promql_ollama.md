# PromQL — Performance of Ollama

[Manual index](../../readme.md) · [Supplementary material](../../readme.md#supplementary-material)

Queries taken from the indicated sections of the manual. Variables in Grafana (such as `$__range` or `${Agent:regex}`) are interpreted within Grafana. You need to replace them if they run outside the dashboard. Queries with test identifiers must be adapted to the trace to be analyzed.

## 9.3. Host system resource monitor

[Explanation and configuration](../../docs/09_ollama_monitoring.md#93-monitoring-of-ollama-resources)

In Grafana → Explore → Prometheus, check the receipt of metrics:

```promql
{__name__=~"ollama_host_.*"}
```

## 9.4. Performance metrics by inference

[Explanation and configuration](../../docs/09_ollama_monitoring.md#94-monitoring-the-performance-of-inferences)

Generate a joint request and check:

```promql
{__name__=~"ollama_inference_.*"}
```

Inquiry 3

```promql
sum by (service_name) (ollama_inference_total_seconds_count)
```

Query 4

```promql
sum by (service_name) (ollama_inference_total_seconds_sum)
/
sum by (service_name) (ollama_inference_total_seconds_count)
```

## 9.5. Dashboard 4 — Ollama Performance Monitoring

[Explanation and configuration](../../docs/09_ollama_monitoring.md#95-dashboard-4--ollama-performance-monitoring)

**1. Ollama Status — Stat**

```promql
ollama_host_up
```

**2. Loaded Models — Stat, integer, blue**

```promql
ollama_host_loaded_models
```

**3. Average Inference Time — Stat, seconds, 2 decimals**

```promql
sum(
  increase(ollama_inference_total_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

**4. Average Generation Speed — Stat, tok/s, 2 decimals**

```promql
sum(
  increase(ollama_inference_generation_tokens_per_second_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_generation_tokens_per_second_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

**5. Ollama CPU Usage — Time series, Percent (0-100)**

```promql
ollama_host_cpu_percent
```

**6. Ollama Memory Usage — Time series, bytes IEC, unstacked**

```promql
ollama_host_rss_bytes
```

Inquiry 11

```promql
ollama_host_model_memory_bytes
```

**7. Average Inference Time by Agent (5 min) — Time series, seconds**

```promql
sum by (service_name) (
  rate(ollama_inference_total_seconds_sum{
    service_name=~"${Agent:regex}"
  }[5m])
)
/
sum by (service_name) (
  rate(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[5m])
)
```

**8. Generation Speed by Agent (5 min) — Time series, tok/s**

```promql
sum by (service_name) (
  rate(ollama_inference_generation_tokens_per_second_sum{
    service_name=~"${Agent:regex}"
  }[5m])
)
/
sum by (service_name) (
  rate(ollama_inference_generation_tokens_per_second_count{
    service_name=~"${Agent:regex}"
  }[5m])
)
```

**9. Average Model Load Time — Stat, seconds, 2 decimals**

```promql
sum(
  increase(ollama_inference_load_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_load_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

**10. Average Prompt Evaluation Time — Stat, seconds, 2 decimal places**

```promql
sum(
  increase(ollama_inference_prompt_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_prompt_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

**11. Average Token Generation Time — Stat, seconds, 2 decimals**

```promql
sum(
  increase(ollama_inference_generation_seconds_sum{
    service_name=~"${Agent:regex}"
  }[$__range])
)
/
sum(
  increase(ollama_inference_generation_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

**12. Loaded Model Memory — Stat, bytes IEC, 2 decimals**

```promql
ollama_host_model_memory_bytes
```

**13. Inference Calls by Agent — Bar gauge, horizontal, Basic, single blue color**

```promql
sum by (service_name) (
  increase(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```
