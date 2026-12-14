# 7. Mètriques de Kubernetes, recursos, escalat i HPA

En aquest apartat veurem com monitoritzar la CPU, la memòria i l'estat dels Pods des de Grafana. També comprovarem com Kubernetes pot repartir les peticions, recuperar Pods eliminats i ajustar automàticament el nombre de rèpliques.

## 7.1. Metrics Server i recursos

Metrics Server permet consultar el consum actual de CPU i memòria amb `kubectl top`. Kubernetes també utilitza aquestes dades per escalar automàticament els agents. Prometheus, en canvi, permet guardar i consultar l'evolució de les mètriques al llarg del temps.

**Instal·lació (macOS, Linux i Windows):**

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl rollout status deployment/metrics-server -n kube-system
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods
```

### Solució als errors de certificats

Si Metrics Server no funciona a Docker Desktop per un error de certificat del kubelet, aplicar l'ajust següent. Primer cal comprovar que `--kubelet-insecure-tls` no estigui ja configurat. Si no hi ha cap error, no cal fer aquest pas.

**macOS i Linux (zsh/bash):**

```bash
kubectl -n kube-system get deployment metrics-server \
  -o jsonpath='{.spec.template.spec.containers[0].args}'
# Només si l'argument encara no existeix:
kubectl -n kube-system patch deployment metrics-server --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl rollout status deployment/metrics-server -n kube-system
kubectl top pods
```

**Windows (PowerShell 7):**

```powershell
kubectl -n kube-system get deployment metrics-server `
  -o jsonpath='{.spec.template.spec.containers[0].args}'
# Només si l'argument encara no existeix:
$patch = '[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
$patch | Set-Content -Encoding utf8 metrics-server-patch.json
kubectl -n kube-system patch deployment metrics-server --type=json `
  --patch-file metrics-server-patch.json
Remove-Item metrics-server-patch.json
kubectl rollout status deployment/metrics-server -n kube-system
kubectl top pods
```

Aquest ajust desactiva la verificació del certificat del kubelet i només és adequat per a l'entorn local de la pràctica. Si les mètriques continuen sense aparèixer, consultar els logs:

```bash
kubectl logs -n kube-system deployment/metrics-server --tail=50
```

### Recursos dels agents

Als manifests dels agents es defineixen dos valors:

- **Requests:** recursos que Kubernetes té en compte per assignar els Pods als nodes.
- **Limits:** recursos màxims que pot utilitzar el contenidor. Superar el límit de memòria pot provocar que s'aturi.

En aquesta pràctica, el request de CPU és de 100m (0,1 nuclis) i el limit és de 500m (0,5 nuclis). L'HPA utilitza el request com a referència.

## 7.2. Collector de mètriques de Pods

Per visualitzar el consum de CPU i memòria a Grafana, utilitzarem el Collector definit a `k8s/otel-k8s-metrics.yaml`. Aquest Collector s'executa com a DaemonSet i recull dades dels Pods de cada node cada 15 segons. Les envia a Prometheus a través de Grafana LGTM.

Des del directori `code/src/03-multi-agent-observability/`, executar (macOS, Linux i Windows):

```bash
kubectl apply -f k8s/otel-k8s-metrics.yaml
kubectl rollout status daemonset/otel-k8s-metrics -n kube-system
kubectl logs daemonset/otel-k8s-metrics -n kube-system --tail=30
```

A **Grafana → Explore → Prometheus**, comprovar que arriben les mètriques:

```promql
{__name__=~"k8s_pod_.*"}
```

Les dues mètriques principals són `k8s_pod_cpu_time_seconds_total` (temps de CPU acumulat) i `k8s_pod_memory_working_set_bytes` (memòria activa del Pod). Per obtenir el consum de CPU cal calcular-ne la taxa de canvi.

## 7.3. Collector de l'estat del clúster

El segon Collector, definit a `k8s/otel-k8s-cluster.yaml`, consulta l'estat dels agents al namespace `default`. Permet saber quantes rèpliques hi ha, quins Pods estan disponibles, quins límits tenen i si s'han produït reinicis.

A diferència del Collector anterior, només necessita una rèplica per consultar l'estat del clúster sense duplicar les dades.

**Desplegament (macOS, Linux i Windows):**

```bash
kubectl apply -f k8s/otel-k8s-cluster.yaml
kubectl rollout status deployment/otel-k8s-cluster -n kube-system
kubectl logs deployment/otel-k8s-cluster -n kube-system --tail=30
```

A **Grafana → Explore → Prometheus**, executar:

```promql
{__name__=~"k8s_(deployment|container|pod_phase).*"}
```

Amb els dos Collectors podem veure tant els recursos consumits com l'estat dels agents.

```mermaid
flowchart LR
    A[Kubelet] --> B[otel-k8s-metrics]
    C[API de Kubernetes] --> D[otel-k8s-cluster]
    B --> E[Grafana LGTM]
    D --> E
    E --> F[Prometheus]
    F --> G[Grafana]
```

Els Collectors utilitzen la configuració de connexió del clúster local. La verificació TLS relaxada del kubelet al Collector de recursos també és un ajust de laboratori, no de producció.

## 7.4. Dashboard 2 — Kubernetes Infrastructure Monitoring

Importar el [JSON original del dashboard](../code/src/03-multi-agent-observability/dashboards/Kubernetes%20Infrastructure%20Monitoring.json) des de **Dashboards → New → Import** i seleccionar Prometheus com a font de dades. Seleccionar un interval de 5 o 15 minuts.

Si es prefereix crear el dashboard manualment, afegir els deu panells següents. Utilitzar consultes Instant per als valors actuals (Stat, Gauge i Bar gauge) i Range per a les gràfiques (Time series).

**1. Observed Agent Pods — Stat**

Mostra el nombre total de rèpliques disponibles dels tres agents.

```promql
sum(
  k8s_deployment_available{
    namespace="default",
    deployment=~"(supervisor|flight|weather)-agent"
  }
)
```

**2. Total CPU Usage — Stat**

Mostra el consum total de CPU dels agents, en mil·linuclis (m).

```promql
sum(
  1000 * rate(k8s_pod_cpu_time_seconds_total{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }[2m])
)
```

**3. Total Memory Usage — Stat**

Mostra la memòria activa total dels Pods, en MiB.

```promql
sum(
  k8s_pod_memory_working_set_bytes{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
) / 1024 / 1024
```

**4. CPU Usage by Pod — Time series**

Permet veure l'evolució del consum de CPU de cada Pod (m).

```promql
1000 * rate(k8s_pod_cpu_time_seconds_total{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
}[2m])
```

**5. Memory Usage by Pod — Time series**

Permet veure l'evolució de la memòria activa de cada Pod (MiB).

```promql
k8s_pod_memory_working_set_bytes{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
} / 1024 / 1024
```

**6. CPU Limit Utilization by Pod — Gauge**

Mostra quin percentatge del límit de CPU utilitza cada Pod.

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

Mostra quin percentatge del límit de memòria utilitza cada Pod.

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

Compara les rèpliques que Kubernetes hauria de mantenir (Desired) amb les que estan disponibles (Available).

Consulta A — Desired:

```promql
k8s_deployment_desired{
  namespace="default",
  deployment=~"(supervisor|flight|weather)-agent"
}
```

Consulta B — Available:

```promql
k8s_deployment_available{
  namespace="default",
  deployment=~"(supervisor|flight|weather)-agent"
}
```

**9. Container Restarts — Stat**

Mostra el nombre de reinicis dels contenidors de cada Pod.

```promql
sum by (pod) (
  k8s_container_restarts{
    namespace="default",
    pod=~"(supervisor|flight|weather)-agent-.*"
  }
)
```

**10. Pod Status — Stat**

Mostra l'estat de cada Pod.

```promql
k8s_pod_phase{
  namespace="default",
  pod=~"(supervisor|flight|weather)-agent-.*"
}
```

Configurar els Value mappings del dashboard:

| Valor | Estat     | Color          |
| ----- | --------- | -------------- |
| 1     | Pending   | Groc           |
| 2     | Running   | Verd           |
| 3     | Succeeded | Blau           |
| 4     | Failed    | Vermell        |
| 5     | Unknown   | Color del text |

Aquests són els valors de l'export original. Comprovar que coincideixin amb la versió del Collector utilitzada.

### Configuració dels panells

- CPU: les consultes ja retornen mil·linuclis (m). Afegir el sufix `m`.
- Memòria: les consultes ja retornen MiB. Seleccionar el sufix o la unitat MiB sense tornar a convertir les dades.
- Gauges de CPU i memòria: unitat Percent (0-100), mínim 0, màxim 100, dos decimals i llindars de 70 % (groc) i 90 % (vermell).
- Container Restarts: llindars d'1 (groc) i 3 (vermell).
- Panells per Pod: llegenda `{{pod}}`. A Replicas by Agent, utilitzar `{{deployment}} - Desired` i `{{deployment}} - Available`.

![Dashboard d'infraestructura amb tres Pods disponibles.](img/infraestructura.png)
![Dashboard d'infraestructura amb tres Pods disponibles.](img/infraestructura2.png)

Quan es creen Pods nous, les gràfiques poden mostrar també els noms dels Pods antics. Això no vol dir que tots continuïn actius. Per comprovar els Pods actuals, executar `kubectl get pods`.

## 7.5. Escalat manual i balanceig de càrrega

En aquesta prova augmentarem el Flight Agent d'una a dues rèpliques per veure com es reparteixen les peticions. El supervisor continua utilitzant el mateix Service, sense haver de modificar el codi.

Fer aquesta prova abans d'activar l'HPA. Si ja està actiu, es pot eliminar temporalment amb `kubectl delete hpa flight-agent` i tornar-lo a desplegar a l'apartat 7.7.

**Escalar el Flight Agent (macOS, Linux i Windows):**

```bash
kubectl scale deployment flight-agent --replicas=2
kubectl rollout status deployment/flight-agent
kubectl get pods -l app=flight-agent -o wide
kubectl get endpointslices -l kubernetes.io/service-name=flight-agent
```

Amb dues rèpliques, Kubernetes distribueix les connexions entre els Pods disponibles. El repartiment no ha de ser necessàriament igual.

Mantenir actiu el port-forward del supervisor (`localhost:8003`) i enviar vuit peticions. Cada resposta indica el Pod que ha atès la delegació.

**macOS i Linux (zsh/bash):**

```bash
for i in {1..8}; do
  curl -sS -X POST http://localhost:8003/chat \
    -H 'Content-Type: application/json' \
    -d '{"mensaje":"Calcula el tiempo de vuelo para 480 NM a 320 nudos."}' \
    | python3 -c 'import json,sys; d=json.load(sys.stdin); print([(x.get("pod"),x.get("ok")) for x in d.get("delegaciones",[])])'
done
```

**Windows (PowerShell 7):**

```powershell
$body = @{ mensaje = 'Calcula el tiempo de vuelo para 480 NM a 320 nudos.' } | ConvertTo-Json
1..8 | ForEach-Object {
  $r = Invoke-RestMethod -Uri http://localhost:8003/chat -Method Post `
    -ContentType 'application/json; charset=utf-8' -Body $body
  $r.delegaciones | Select-Object pod, ok
}
```

A la prova realitzada, un Pod va atendre cinc peticions i l'altre tres, sense errors. Esperar que acabin totes les peticions abans de canviar el nombre de rèpliques. A l'[apartat 10](10_proves_rendiment.md) es presenten altres proves de rendiment amb peticions concurrents.

## 7.6. Self-healing

Kubernetes pot recuperar automàticament un Pod quan s'elimina o falla. Per comprovar-ho, mantenir dues rèpliques del Flight Agent i eliminar-ne un dels Pods.

**macOS, Linux i Windows:**

```bash
kubectl get pods -l app=flight-agent
kubectl delete pod NOM_DEL_POD
kubectl get pods -l app=flight-agent -w
```

Substituir `NOM_DEL_POD` pel nom que apareix a la primera ordre. Kubernetes crearà un Pod nou per recuperar les dues rèpliques. Una petició que s'estigués executant al Pod eliminat podria fallar.

Quan el Pod nou estigui en estat Running i preparat, prémer Ctrl+C per sortir de la visualització i tornar a una rèplica:

```bash
kubectl scale deployment flight-agent --replicas=1
kubectl rollout status deployment/flight-agent
```

## 7.7. Horizontal Pod Autoscaler (HPA)

L'HPA permet augmentar o reduir automàticament el nombre de rèpliques d'un agent segons la càrrega de treball.

En aquesta pràctica, l'HPA del Flight Agent està configurat amb:

| Paràmetre          | Valor            |
| ------------------ | ---------------- |
| Agent              | Flight Agent     |
| Mínim de rèpliques | 1                |
| Màxim de rèpliques | 3                |
| Objectiu de CPU    | 50 % del request |

Com que el request és de 100m, l'objectiu correspon a un consum mitjà de 50m per Pod. No representa el 50 % de tota la CPU de l'ordinador.

Aquesta configuració ja està definida al fitxer `k8s/flight-agent-hpa.yaml`:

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

**Desplegar i comprovar l'HPA (macOS, Linux i Windows):**

```bash
kubectl apply -f k8s/flight-agent-hpa.yaml
kubectl get hpa
kubectl describe hpa flight-agent
```

### Prova d'escalat automàtic

Per comprovar que funciona, generarem càrrega artificial de CPU durant 90 segons al Flight Agent. No cal enviar peticions contínuament al model d'IA.

En una terminal, observar els canvis en temps real:

```bash
kubectl get hpa -w
```

En una altra terminal, executar la prova segons el sistema operatiu:

**macOS i Linux (zsh/bash):**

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

En la prova realitzada, Kubernetes va augmentar el nombre de rèpliques fins a tres i, quan va disminuir la càrrega, va tornar a una. La reducció no és immediata.

També podem consultar els esdeveniments d'escalat i comprovar el nombre de Pods:

```bash
kubectl describe hpa flight-agent
kubectl get pods -l app=flight-agent
```

Aquesta prova demostra el funcionament de l'HPA amb càrrega artificial. En una aplicació real, els agents poden estar esperant la resposta d'Ollama sense consumir gaire CPU. Per això, augmentar les rèpliques no garanteix que el sistema d'IA respongui més ràpid. Ho comprovarem a l'apartat 10.
