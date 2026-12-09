# PromQL — Rendiment d’Ollama

[Índex del manual](../../README.md) · [Índex de consultes](README.md)

Consultes extretes dels apartats indicats del manual. Les variables de Grafana (com `$__range` o `${Agent:regex}`) s’interpreten dins de Grafana. Cal substituir-les si s’executen fora del dashboard. Les consultes amb identificadors de prova s’han d’adaptar a la traça que es vulgui analitzar.

## 9.3. Monitor de recursos del sistema host

[Explicació i configuració](../../docs/09_ollama_monitoring.md#93-monitor-de-recursos-del-sistema-host)

A Grafana → Explore → Prometheus, comprovar la recepció de mètriques:

```promql
{__name__=~"ollama_host_.*"}
```

## 9.4. Mètriques de rendiment per inferència

[Explicació i configuració](../../docs/09_ollama_monitoring.md#94-mètriques-de-rendiment-per-inferència)

Generar una petició conjunta i comprovar:

```promql
{__name__=~"ollama_inference_.*"}
```

Consulta 3

```promql
sum by (service_name) (ollama_inference_total_seconds_count)
```

Consulta 4

```promql
sum by (service_name) (ollama_inference_total_seconds_sum)
/
sum by (service_name) (ollama_inference_total_seconds_count)
```

## 9.5. Dashboard 4 — Ollama Performance Monitoring

[Explicació i configuració](../../docs/09_ollama_monitoring.md#95-dashboard-4--ollama-performance-monitoring)

**1. Ollama Status — Stat**

```promql
ollama_host_up
```

**2. Loaded Models — Stat, enter, blau**

```promql
ollama_host_loaded_models
```

**3. Average Inference Time — Stat, segons, 2 decimals**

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

**6. Ollama Memory Usage — Time series, bytes IEC, sense apilar**

```promql
ollama_host_rss_bytes
```

Consulta 11

```promql
ollama_host_model_memory_bytes
```

**7. Average Inference Time by Agent (5 min) — Time series, segons**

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

**9. Average Model Load Time — Stat, segons, 2 decimals**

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

**10. Average Prompt Evaluation Time — Stat, segons, 2 decimals**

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

**11. Average Token Generation Time — Stat, segons, 2 decimals**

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

**13. Inference Calls by Agent — Bar gauge, horitzontal, Basic, color blau únic**

```promql
sum by (service_name) (
  increase(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```
