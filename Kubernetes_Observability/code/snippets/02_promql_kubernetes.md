# PromQL — Infraestructura Kubernetes

[Índex del manual](../../README.md) · [Índex de consultes](README.md)

Consultes extretes dels apartats indicats del manual. Les variables de Grafana (com `$__range` o `${Agent:regex}`) s’interpreten dins de Grafana. Cal substituir-les si s’executen fora del dashboard. Les consultes amb identificadors de prova s’han d’adaptar a la traça que es vulgui analitzar.

## 7.2. Collector de mètriques de Pods

[Explicació i configuració](../../docs/07_kubernetes_monitoring.md#72-collector-de-mètriques-de-pods)

En Grafana → Explore → Prometheus, buscar les mètriques rebudes:

```promql
{__name__=~"k8s_pod_.*"}
```

## 7.3. Collector de l'estat del clúster

[Explicació i configuració](../../docs/07_kubernetes_monitoring.md#73-collector-de-lestat-del-clúster)

Consultes de comprovació a Prometheus:

```promql
{__name__=~"k8s_(deployment|container|pod_phase).*"}
```

## 7.4. Dashboard 2 — Kubernetes Infrastructure Monitoring

[Explicació i configuració](../../docs/07_kubernetes_monitoring.md#74-dashboard-2--kubernetes-infrastructure-monitoring)

**CPU Usage by Pod**

```promql
1000 * rate(k8s_pod_cpu_time_seconds_total{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
}[2m])
```

**Pod Status**

```promql
k8s_pod_phase{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
}
```

**Memory Usage by Pod**

```promql
k8s_pod_memory_working_set_bytes{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
} / 1024 / 1024
```

**Total CPU Usage**

```promql
sum(
  1000 * rate(k8s_pod_cpu_time_seconds_total{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }[2m])
)
```

**Total Memory Usage**

```promql
sum(
  k8s_pod_memory_working_set_bytes{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
) / 1024 / 1024
```

**Observed Agent Pods**

```promql
sum(
  k8s_deployment_available{
    namespace="default",
    deployment=~"(supervisor|flight|weather)-agent"
  }
)
```

**CPU Limit Utilization by Pod**

```promql
100 *
sum by (namespace, pod) (
  rate(k8s_pod_cpu_time_seconds_total{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }[2m])
)
/
sum by (namespace, pod) (
  k8s_container_cpu_limit{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
)
```

**Memory Limit Utilization by Pod**

```promql
100 *
sum by (namespace, pod) (
  k8s_pod_memory_working_set_bytes{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
)
/
sum by (namespace, pod) (
  k8s_container_memory_limit_bytes{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
)
```

**Replicas by Agent**

```promql
k8s_deployment_desired{
  namespace="default",
  deployment=~"(supervisor|flight|weather)-agent"
}
```

Consulta 12

```promql
k8s_deployment_available{
  namespace="default",
  deployment=~"(supervisor|flight|weather)-agent"
}
```

**Container Restarts**

```promql
sum by (pod) (
  k8s_container_restarts{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
)
```
