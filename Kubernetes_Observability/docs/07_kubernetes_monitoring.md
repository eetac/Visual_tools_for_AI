# 7. Kubernetes metrics, resources, scaling and HPA

In this section we will see how to monitor the CPU, the memory and the status of the Pods from the Grafana. We will also check how Kubernetes can split requests, recover dropped Pods, and automatically adjust the number of replicas.

## 7.1. Metrics Server and resources

Metrics Server allows you to check the current consumption of CPU and memory with `kubectl top`. Kubernetes also uses this data to automatically scale agents. Prometheus, on the other hand, allows you to save and consult the evolution of the metrics over time.

**Installation (macOS, Linux and Windows):**

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl rollout status deployment/metrics-server -n kube-system
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods
```

### Solution to certificate errors

If Metrics Server does not work on Docker Desktop due to a kubelet certificate error, apply the following adjustment. First check that `--kubelet-insecure-tls` is not already configured. If there is no error, you do not need to do this step.

**macOS and Linux (zsh/bash):**

```bash
kubectl -n kube-system get deployment metrics-server \
  -o jsonpath='{.spec.template.spec.containers[0].args}'
# Only if the argument does not already exist:
kubectl -n kube-system patch deployment metrics-server --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl rollout status deployment/metrics-server -n kube-system
kubectl top pods
```

**Windows (PowerShell 7):**

```powershell
kubectl -n kube-system get deployment metrics-server `
  -o jsonpath='{.spec.template.spec.containers[0].args}'
# Only if the argument does not already exist:
$patch = '[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
$patch | Set-Content -Encoding utf8 metrics-server-patch.json
kubectl -n kube-system patch deployment metrics-server --type=json `
  --patch-file metrics-server-patch.json
Remove-Item metrics-server-patch.json
kubectl rollout status deployment/metrics-server -n kube-system
kubectl top pods
```

This setting disables the kubelet certificate verification and is only suitable for the on-premises environment of the practice. If the metrics still don't appear, check the logs:

```bash
kubectl logs -n kube-system deployment/metrics-server --tail=50
```

### Agent resources

Two values are defined in agent manifests:

- **Requests:** resources that Kubernetes takes into account to allocate Pods to nodes.
- **Limits:** maximum resources the container can use. Exceeding the memory limit may cause it to crash.

In this practice, the request for CPU is 100m (0.1 cores) and the limit is 500m (0.5 cores). The HPA uses the request as a reference.

## 7.2. Pod metrics collector

To view the consumption of CPU and memory in Grafana, we will use the Collector defined in `k8s/otel-k8s-metrics.yaml`. This Collector runs as a DaemonSet and collects data from each node's Pods every 15 seconds. It sends them to Prometheus via Grafana LGTM.

From the `code/src/03-multi-agent-observability/` directory, run (macOS, Linux and Windows):

```bash
kubectl apply -f k8s/otel-k8s-metrics.yaml
kubectl rollout status daemonset/otel-k8s-metrics -n kube-system
kubectl logs daemonset/otel-k8s-metrics -n kube-system --tail=30
```

In **Grafana → Explore → Prometheus**, check that the metrics arrive:

```promql
{__name__=~"k8s_pod_.*"}
```

The two main metrics are `k8s_pod_cpu_time_seconds_total` (accumulated CPU time) and `k8s_pod_memory_working_set_bytes` (Pod active memory). To obtain the consumption of CPU it is necessary to calculate the exchange rate.

## 7.3. Cluster state collector

The second Collector, defined in `k8s/otel-k8s-cluster.yaml`, queries the status of agents in the `default` namespace. It lets you know how many replicas there are, which Pods are available, what their limits are, and if restarts have occurred.

Unlike Collector above, it only needs one replica to query cluster status without duplicating data.

**Deployment (macOS, Linux and Windows):**

```bash
kubectl apply -f k8s/otel-k8s-cluster.yaml
kubectl rollout status deployment/otel-k8s-cluster -n kube-system
kubectl logs deployment/otel-k8s-cluster -n kube-system --tail=30
```

In **Grafana → Explore → Prometheus**, execute:

```promql
{__name__=~"k8s_(deployment|container|pod_phase).*"}
```

With both Collectors we can see both the resources consumed and the state of the agents.

```mermaid
flowchart LR
    A[Kubelet] --> B[otel-k8s-metrics]
    C[API from Kubernetes] --> D[otel-k8s-cluster]
    B --> E[Grafana LGTM]
    D --> E
    E --> F[Prometheus]
    F --> G[Grafana]
```

The Collectors use the local cluster connection settings. The relaxed TLS verification of the kubelet to the resource Collector is also a lab tweak, not a production one.

## 7.4. Dashboard 2 — Kubernetes Infrastructure Monitoring

Import the original [JSON from dashboard](../code/src/03-multi-agent-observability/dashboards/Kubernetes%20Infrastructure%20Monitoring.json) from **Dashboards → New → Import** and select Prometheus as the data source. Select an interval of 5 or 15 minutes.

If you prefer to create the dashboard manually, add the following ten panels. Use Instant queries for current values (Stat, Gauge and Bar gauge) and Range for graphs (Time series).

**1. Observed Agent Pods — Stat**

Shows the total number of replicas available for all three agents.

```promql
sum(
  k8s_deployment_available{
    namespace="default",
    deployment=~"(supervisor|flight|weather)-agent"
  }
)
```

**2. Total CPU Usage — Stat**

Shows the total CPU consumption of the agents, in millinuclei (m).

```promql
sum(
  1000 * rate(k8s_pod_cpu_time_seconds_total{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }[2m])
)
```

**3. Total Memory Usage — Stat**

Shows the total active memory of Pods, in MiB.

```promql
sum(
  k8s_pod_memory_working_set_bytes{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
) / 1024 / 1024
```

**4. CPU Usage by Pod — Time series**

Allows you to see the evolution of CPU consumption for each Pod (m).

```promql
1000 * rate(k8s_pod_cpu_time_seconds_total{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
}[2m])
```

**5. Memory Usage by Pod — Time series**

Allows you to see the evolution of the active memory of each Pod (MiB).

```promql
k8s_pod_memory_working_set_bytes{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
} / 1024 / 1024
```

**6. CPU Limit Utilization by Pod — Gauge**

Shows what percentage of CPU's limit each Pod uses.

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

**7. Memory Limit Utilization by Pod — Gauge**

Shows what percentage of the memory limit is used by each Pod.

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

**8. Replicas by Agent — Bar gauge**

Compares the replicas that Kubernetes should maintain (Desired) with those that are available (Available).

Query A — Desired:

```promql
k8s_deployment_desired{
  namespace="default",
  deployment=~"(supervisor|flight|weather)-agent"
}
```

Inquiry B — Available:

```promql
k8s_deployment_available{
  namespace="default",
  deployment=~"(supervisor|flight|weather)-agent"
}
```

**9. Container Restarts — Stat**

Shows the number of container restarts for each Pod.

```promql
sum by (pod) (
  k8s_container_restarts{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
)
```

**10. Pod Status — Stat**

Shows the status of each Pod.

```promql
k8s_pod_phase{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
}
```

Configure the Value mappings of the dashboard:

| Value | Status     | Color          |
| ----- | --------- | -------------- |
| 1     | Pending   | Yellow           |
| 2     | Running   | Green           |
| 3     | Succeeded | Blue           |
| 4     | Failed    | Red        |
| 5     | Unknown   | Text color |

These are the values from the original export. Check that they match the version of the Collector used.

### Configuration of panels

- CPU: Queries already return millinuclei (m). Add the suffix `m`.
- Memory: Queries already return MiB. Select the suffix or the MiB unit without re-converting the data.
- CPU gauges and memory: Percent unit (0-100), minimum 0, maximum 100, two decimal places and 70% (yellow) and 90% (red) thresholds.
- Container Restarts: Thresholds of 1 (yellow) and 3 (red).
- Panels for Pod: legend `{{pod}}`. In Replicas by Agent, use `{{deployment}} - Desired` and `{{deployment}} - Available`.

![Infrastructure dashboard with three available Pods.](img/infrastructure.png)
![Infrastructure dashboard with three available Pods.](img/infrastructure2.png)

When creating new Pods, the graphics may also show the names of the old Pods. This does not mean that they will all remain active. To check the current Pods, run `kubectl get pods`.

## 7.5. Manual scaling and load balancing

In this test we will increase the Flight Agent from one to two replicas to see how requests are distributed. The supervisor continues to use the same Service, without having to modify the code.

Do this test before activating the HPA. If it is already active, it can be temporarily removed with `kubectl delete hpa flight-agent` and redeployed in the 7.7 section.

**Scale the Flight Agent (macOS, Linux and Windows):**

```bash
kubectl scale deployment flight-agent --replicas=2
kubectl rollout status deployment/flight-agent
kubectl get pods -l app=flight-agent -o wide
kubectl get endpointslices -l kubernetes.io/service-name=flight-agent
```

With two replicas, Kubernetes distributes connections among the available Pods. The distribution does not necessarily have to be equal.

Keep supervisor port-forward (`localhost:8003`) active and send eight requests. Each response indicates the Pod that attended the delegation.

**macOS and Linux (zsh/bash):**

```bash
for i in {1..8}; do
  curl -sS -X POST http://localhost:8003/chat \
    -H 'Content-Type: application/json' \
    -d '{"mensaje":"Calculate the flight time for 480 NM at 320 knots."}' \
    | python3 -c 'import json,sys; d=json.load(sys.stdin); print([(x.get("pod"),x.get("ok")) for x in d.get("delegaciones",[])])'
done
```

**Windows (PowerShell 7):**

```powershell
$body = @{ mensaje = 'Calculate the flight time for 480 NM at 320 knots.' } | ConvertTo-Json
1..8 | ForEach-Object {
  $r = Invoke-RestMethod -Uri http://localhost:8003/chat -Method Post `
    -ContentType 'application/json; charset=utf-8' -Body $body
  $r.delegaciones | Select-Object pod, ok
}
```

In the test performed, one Pod served five requests and the other three, without errors. Wait for all requests to finish before changing the number of replicas. Other performance tests with concurrent requests are presented in [section 10](10_performance_tests.md).

## 7.6. Self-healing

Kubernetes can automatically recover a Pod when it is deleted or fails. To check this, keep two replicas of the Flight Agent and remove one of the Pods.

**macOS, Linux and Windows:**

```bash
kubectl get pods -l app=flight-agent
kubectl delete pod NOM_DEL_POD
kubectl get pods -l app=flight-agent -w
```

Replace `NOM_DEL_POD` with the name that appears in the first command. Kubernetes will create a new Pod to retrieve both replicas. A request that was running on the removed Pod might fail.

When the new Pod is in Running state and ready, press Ctrl+C to exit the view and return to a replica:

```bash
kubectl scale deployment flight-agent --replicas=1
kubectl rollout status deployment/flight-agent
```

## 7.7. Horizontal Pod Autoscaler (HPA)

The HPA allows you to automatically increase or decrease the number of replicas of an agent based on the workload.

In this practice, Flight Agent HPA is configured with:

| Parameter          | Value            |
| ------------------ | ---------------- |
| Agent              | Flight Agent     |
| Minimum replicas | 1                |
| Maximum replicas | 3                |
| Target of CPU    | 50% of the request |

Since the request is 100m, the target corresponds to an average consumption of 50m per Pod. It does not represent 50% of the total CPU of the computer.

This setting is already defined in the file `k8s/flight-agent-hpa.yaml`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: flight-agent
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: flight-agent
  minReplicas: 1
  maxReplicas: 3
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
```

**Deploy and check the HPA (macOS, Linux and Windows):**

```bash
kubectl apply -f k8s/flight-agent-hpa.yaml
kubectl get hpa
kubectl describe hpa flight-agent
```

### Auto scaling test

To check that it works, we will generate artificial load of CPU for 90 seconds in the Flight Agent. No need to continuously send requests to the AI model.

In a terminal, watch the changes in real time:

```bash
kubectl get hpa -w
```

In another terminal, run the test according to the operating system:

**macOS and Linux (zsh/bash):**

```bash
kubectl exec -i deployment/flight-agent -- python - <<'PY'
import time
end = time.monotonic() + 90
while time.monotonic() < end:
    pass
PY
```

**Windows (PowerShell 7):**

```powershell
@'
import time
end = time.monotonic() + 90
while time.monotonic() < end:
    pass
'@ | kubectl exec -i deployment/flight-agent -- python -
```

In the test run, Kubernetes increased the number of replicas to three, and when the load decreased, it went back to one. The reduction is not immediate.

We can also check the scaling events and check the number of Pods:

```bash
kubectl describe hpa flight-agent
kubectl get pods -l app=flight-agent
```

This test demonstrates the operation of the HPA under artificial load. In a real application, agents may be waiting for the response from Ollama without consuming much CPU. Therefore, increasing the replicas does not guarantee that the AI ​​system will respond faster. We will check it in section 10.
