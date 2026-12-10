# 7. Mètriques de Kubernetes, recursos, escalat i HPA

## 7.1. Metrics Server i recursos

Kubernetes necessita mètriques de recursos per executar `kubectl top` i un HPA basat en CPU. Metrics Server obté aquestes dades del kubelet i les exposa mitjançant l'API metrics.k8s.io. És diferent de Prometheus, ja que el seu objectiu és oferir mesures recents als components de Kubernetes, no crear un historial de monitorització.

Instal·lació de referència per a un clúster local compatible:

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl rollout status deployment/metrics-server -n kube-system
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl top nodes
kubectl top pods
```

Si a Docker Desktop apareixen errors de certificats del kubelet perquè el certificat no és vàlid per a l'adreça IP emprada, es pot aplicar el següent ajust exclusivament al clúster de laboratori. Revisar abans els arguments actuals per no afegir el mateix argument dues vegades.

**macOS i Linux (zsh/bash)**

```bash
kubectl -n kube-system get deployment metrics-server \
  -o jsonpath='{.spec.template.spec.containers[0].args}'
# Només si l'argument encara no existeix:
kubectl -n kube-system patch deployment metrics-server --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl rollout status deployment/metrics-server -n kube-system
kubectl top pods
```

**Windows (PowerShell 7)**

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

L'opció desactiva la verificació del certificat del kubelet (no és apropiat fer això per a producció). Si l'API de mètriques no està disponible durant els primers instants, comprovar `kubectl logs -n kube-system deployment/metrics-server --tail=50` i l'estat de l'APIService.

En els tres agents de la versió final, 100m de CPU equival a 0,1 nucli i 500m a 0,5 nuclis. Els requests indiquen recursos reservats a efectes de planificació, els limits fixen els màxims permesos. La CPU pot ser limitada pel runtime i superar el límit de memòria pot provocar la terminació del contenidor. L'HPA basat en CPU utilitza els requests com a referència, no els limits.

## 7.2. Collector de mètriques de Pods

El manifest `k8s/otel-k8s-metrics.yaml` defineix un ServiceAccount, permisos RBAC de lectura de nodes/stats, un ConfigMap i un DaemonSet amb el receptor `kubeletstats`. El Collector consulta el kubelet a `https://${env:K8S_NODE_IP}:10250` cada 15 segons. La variable K8S_NODE_IP s'obté de `status.hostIP` del Pod. S'utilitza l'autenticació ServiceAccount i, en aquest entorn local, `insecure_skip_verify: true`.

El processador transform afegeix les etiquetes `pod` i `namespace` als punts de dades. El processador batch agrupa dades i l'exportador otlphttp les envia a `http://host.docker.internal:4318`. El DaemonSet permet executar un Collector per node elegible i obtenir la telemetria local d'aquell node.

```bash
kubectl apply -f k8s/otel-k8s-metrics.yaml
kubectl rollout status daemonset/otel-k8s-metrics -n kube-system
kubectl logs daemonset/otel-k8s-metrics -n kube-system --tail=30
```

En Grafana → Explore → Prometheus, buscar les mètriques rebudes:

```promql
{__name__=~"k8s_pod_.*"}
```

En la pràctica, les mètriques de CPU i memòria utilitzades són `k8s_pod_cpu_time_seconds_total` i `k8s_pod_memory_working_set_bytes`. La primera és un comptador acumulatiu de temps de CPU i cal calcular-ne la taxa de canvi. La segona és una mesura del conjunt de memòria activa, no tota la memòria del Mac.

## 7.3. Collector de l'estat del clúster

Per consultar l'estat declarat i observat de Deployments i Pods s'utilitza un altre Collector. `k8s/otel-k8s-cluster.yaml` desplega una única rèplica amb el receptor `k8s_cluster`. Consulta el namespace default, amb permisos de lectura concedits mitjançant Role i RoleBinding. Afegeix etiquetes de namespace, Pod, contenidor i Deployment a les mètriques i les exporta al mateix endpoint OTLP. La rèplica única evita duplicar la recopilació d'estat del clúster.

```bash
kubectl apply -f k8s/otel-k8s-cluster.yaml
kubectl rollout status deployment/otel-k8s-cluster -n kube-system
kubectl logs deployment/otel-k8s-cluster -n kube-system --tail=30
```

Consultes de comprovació a Prometheus:

```promql
{__name__=~"k8s_(deployment|container|pod_phase).*"}
```

La pràctica utilitza `k8s_deployment_desired` i `k8s_deployment_available`, `k8s_container_cpu_limit`, `k8s_container_memory_limit_bytes`, `k8s_container_restarts` i `k8s_pod_phase`.

## 7.4. Dashboard 2 — Kubernetes Infrastructure Monitoring

Crear o importar el [JSON original](../code/src/03-multi-agent-observability/dashboards/Kubernetes%20Infrastructure%20Monitoring.json) de 10 panells i seleccionar Prometheus. L'interval inicial pot ser 5 o 15 minuts. Els panells de valors actuals utilitzen Instant, les sèries temporals utilitzen Range. El filtre de namespace i noms de Pods evita mostrar els components interns del clúster o l'exemple inicial aturat.

| Panell                          | Visualització                                         | Unitat                             |
| ------------------------------- | ----------------------------------------------------- | ---------------------------------- |
| Observed Agent Pods             | Stat: suma de rèpliques disponibles dels Deployments. | Pods                               |
| Total CPU Usage                 | Stat                                                  | Mil·linuclis (m)                   |
| Total Memory Usage              | Stat                                                  | MiB                                |
| CPU Usage by Pod                | Time series                                           | Mil·linuclis (m)                   |
| Memory Usage by Pod             | Time series                                           | MiB                                |
| CPU Limit Utilization by Pod    | Gauge                                                 | % del límit                        |
| Memory Limit Utilization by Pod | Gauge                                                 | % del límit                        |
| Replicas by Agent               | Bar gauge                                             | Rèpliques desitjades i disponibles |
| Container Restarts              | Stat                                                  | Reinicis                           |
| Pod Status                      | Stat                                                  | Fase del Pod                       |

Les consultes següents s'han extret del JSON disponible del dashboard. La mètrica de CPU es multiplica per 1.000 per expressar-la en mil·linuclis. La memòria es divideix per 1.024² per expressar-la en MiB. Si es tria una unitat automàtica de Grafana, s'ha d'evitar una segona conversió. Els gauges de percentatge calculen la relació entre consum i límit configurat dinàmicament, no un valor fix escrit a la consulta.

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

Al panell Pod Status, el JSON original inclou els Value mappings següents:

| Valor | Estat     | Color          |
| ----- | --------- | -------------- |
| 1     | Pending   | Groc           |
| 2     | Running   | Verd           |
| 3     | Succeeded | Blau           |
| 4     | Failed    | Vermell        |
| 5     | Unknown   | Color del text |

Cal verificar que els codis coincideixin amb la versió del receptor instal·lada. Els gauges de CPU i memòria tenen mínim 0, màxim 100, dos decimals i llindars de 70 % (groc) i 90 % (vermell). Container Restarts té llindars d'1 (groc) i 3 (vermell). No són regles d'alerta automàtica.

Les consultes per Pod utilitzen la llegenda `{{pod}}`, les de Replicas by Agent utilitzen `{{deployment}} - Desired` (A) i `{{deployment}} - Available` (B). Els Stats Total CPU Usage i Total Memory Usage no tenen unitat configurada a l'export original, però les expressions ja retornen mil·linuclis i MiB respectivament. Es pot afegir el sufix corresponent sense modificar la consulta.

![Dashboard d'infraestructura amb tres Pods disponibles.](img/infraestructura.png)

En actualitzar els Deployments, els noms dels Pods canvien. Les gràfiques històriques poden mostrar simultàniament noms antics i nous. Això no implica necessàriament que hi hagi més Pods actius. La consulta de rèpliques disponibles del dashboard exportat permet distingir l'estat actual de les sèries històriques. El comandament `kubectl get pods` és una comprovació directa de l'estat actual.

## 7.5. Escalat manual i balanceig de càrrega

El Deployment Flight Agent es pot escalar sense modificar el codi del supervisor. Si hi ha un HPA actiu, aquest pot tornar a modificar les rèpliques. Per reproduir estrictament l'experiment manual, fer-lo abans de crear l'HPA o desactivar-lo temporalment i restaurar-lo després.

```bash
kubectl scale deployment flight-agent --replicas=2
kubectl rollout status deployment/flight-agent
kubectl get pods -l app=flight-agent -o wide
kubectl get endpointslices -l kubernetes.io/service-name=flight-agent
```

Amb dues rèpliques, el Service distribueix les connexions als endpoints disponibles. No s'ha d'esperar un repartiment exactament alternat. El nom del Service no canvia, però el Pod que respon pot ser diferent. El camp `pod` de la resposta permet identificar-lo.

Per provar-ho, mantenir el port-forward del supervisor i enviar vuit peticions que només requereixin Flight Agent:

**macOS i Linux (zsh/bash)**

```bash
for i in {1..8}; do
  curl -sS -X POST http://localhost:8003/chat \
    -H 'Content-Type: application/json' \
    -d '{"mensaje":"Calcula el tiempo de vuelo para 480 NM a 320 nudos."}' \
    | python3 -c 'import json,sys; d=json.load(sys.stdin); print([(x.get("pod"),x.get("ok")) for x in d.get("delegaciones",[])])'
done
```

**Windows (PowerShell 7)**

```powershell
$body = @{ mensaje = 'Calcula el tiempo de vuelo para 480 NM a 320 nudos.' } | ConvertTo-Json
1..8 | ForEach-Object {
  $r = Invoke-RestMethod -Uri http://localhost:8003/chat -Method Post `
    -ContentType 'application/json; charset=utf-8' -Body $body
  $r.delegaciones | Select-Object pod, ok
}
```

En la prova seqüencial realitzada amb dues rèpliques, cinc peticions van ser ateses per un Pod i tres per l'altre, sense errors. Per provar dues peticions simultànies de manera reproduïble, es pot utilitzar el procediment de l'apartat 10. Les peticions han d'acabar abans de canviar el nombre de rèpliques.

## 7.6. Self-healing

Amb dues rèpliques actives, identificar un dels Pods del Flight Agent i eliminar-lo. Cal utilitzar el nom que apareix a l'equip, no un nom històric.

```bash
kubectl get pods -l app=flight-agent
kubectl delete pod NOM_DEL_POD
kubectl get pods -l app=flight-agent -w
```

El Deployment manté l'estat desitjat i crea automàticament un Pod substitut. El Service deixa de dirigir noves connexions al Pod eliminat quan s'actualitzen els endpoints. Una petició que estigués en curs al Pod eliminat podria fallar, l'autorecuperació no garanteix que no es perdi cap petició. A la pràctica es va observar la creació d'un Pod nou i la recuperació de les rèpliques. Després, tornar a una rèplica:

```bash
kubectl scale deployment flight-agent --replicas=1
kubectl rollout status deployment/flight-agent
```

## 7.7. Horizontal Pod Autoscaler (HPA)

Un HPA ajusta automàticament el nombre de rèpliques per aproximar una mètrica a l'objectiu configurat. En aquesta pràctica s'ha utilitzat la CPU del Flight Agent amb un objectiu del 50 % del request, mínim d'una rèplica i màxim de tres. Com que el request és 100m, l'objectiu correspon a uns 50m de CPU per Pod de mitjana. No és el 50 % de tota la CPU del Mac ni del límit de 500m.

La relació bàsica és `rèpliques desitjades = ceil(rèpliques actuals × mètrica actual / mètrica objectiu)`, subjecta a toleràncies, límits i estabilització. En el projecte es conserva el manifest `k8s/flight-agent-hpa.yaml`:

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

```bash
kubectl apply -f k8s/flight-agent-hpa.yaml
kubectl get hpa
kubectl describe hpa flight-agent
```

Per demostrar l'escalat sense generar inferències contínuament, es va executar una càrrega artificial de CPU durant 90 segons al contenidor del Flight Agent. No és una càrrega representativa de l'ús real de l'LLM, ja que permet comprovar el mecanisme de l'HPA. En una terminal observar `kubectl get hpa -w` i, en una altra:

**macOS i Linux (zsh/bash)**

```bash
kubectl exec -i deployment/flight-agent -- python - <<'PY'
import time
end = time.monotonic() + 90
while time.monotonic() < end:
    pass
PY
```

**Windows (PowerShell 7)**

```powershell
@'
import time
end = time.monotonic() + 90
while time.monotonic() < end:
    pass
'@ | kubectl exec -i deployment/flight-agent -- python -
```

A la prova, Kubernetes va augmentar les rèpliques fins a tres i posteriorment va tornar a una quan la càrrega va disminuir. L'escalat descendent no és immediat a causa de la finestra d'estabilització. Els esdeveniments SuccessfulRescale es poden comprovar amb `kubectl describe hpa flight-agent`. Quan s'aplica un HPA declaratiu sobre un creat imperativament pot aparèixer un avís de last-applied-configuration. Una vegada aplicat, es pot validar amb `kubectl apply -f k8s/flight-agent-hpa.yaml --dry-run=server`.

Els Pods tenen poca càrrega de CPU quan esperen la resposta del servidor Ollama. Per tant, un HPA basat només en CPU dels agents no necessàriament detecta la saturació del servidor d'inferència extern. Aquest punt es recupera a les conclusions de rendiment.
