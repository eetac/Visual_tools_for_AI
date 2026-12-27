# PromQL — Kubernetes infrastructure

[Manual index](../../readme.md) · [Supplementary material](../../readme.md#supplementary-material)

Queries taken from the indicated sections of the manual. Variables in Grafana (such as `$__range` or `${Agent:regex}`) are interpreted within Grafana. You need to replace them if they run outside the dashboard. Queries with test identifiers must be adapted to the trace to be analyzed.

## 7.2. Pod metrics collector

[Explanation and configuration](../../docs/07_kubernetes_monitoring.md#72-pod-metrics-collector)

In Grafana → Explore → Prometheus, search for received metrics:

```promql
{__name__=~"k8s_pod_.*"}
```

## 7.3. Cluster state collector

[Explanation and configuration](../../docs/07_kubernetes_monitoring.md#73-cluster-state-collector)

Check Queries in Prometheus:

```promql
{__name__=~"k8s_(deployment|container|pod_phase).*"}
```

## 7.4. Dashboard 2 — Kubernetes Infrastructure Monitoring

[Explanation and configuration](../../docs/07_kubernetes_monitoring.md#74-dashboard-2--kubernetes-infrastructure-monitoring)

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

Query 12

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
