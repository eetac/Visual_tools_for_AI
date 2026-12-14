# 11. Execució completa, aturada i resolució de problemes

Aquest apartat resumeix com executar el sistema multiagent complet, aturar-lo sense perdre la configuració i resoldre els problemes més habituals.

## 11.1. Executar directament l'exemple 3

Es pot executar l'exemple 3 sense haver fet els exemples 1 i 2. Cal tenir Docker Desktop, Kubernetes i Ollama instal·lats i el model `qwen3.5:9b` descarregat.

Situar-se al directori `code/src/03-multi-agent-observability/`.

### 1. Preparar l'entorn

Iniciar Docker Desktop i Ollama. Comprovar que Kubernetes està actiu i que el context seleccionat correspon al clúster local:

```bash
kubectl config current-context
kubectl get nodes
```

Comprovar que l'API d'Ollama respon:

**macOS i Linux (zsh/bash):**

```bash
curl http://localhost:11434/api/tags
```

**Windows (PowerShell 7):**

```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

Si encara no s'ha creat el contenidor Grafana LGTM, seguir l'[apartat 6.2](06_opentelemetry_grafana.md#62-installació-de-grafana-lgtm). Si ja existeix, iniciar-lo:

```bash
docker start grafana-lgtm
```

Instal·lar Metrics Server si encara no està disponible, seguint l'[apartat 7.1](07_kubernetes_monitoring.md#71-metrics-server-i-recursos).

Abans de desplegar el Collector de logs, comprovar el runtime de Kubernetes:

```bash
kubectl get nodes -o wide
```

Consultar la columna `CONTAINER-RUNTIME` i, si cal, adaptar el fitxer `k8s/otel-k8s-logs.yaml` seguint l'[apartat 8.1](08_loki_logging.md#81-recopilació-de-logs-amb-opentelemetry). Es fa servir un únic manifest de logs. La configuració original s'ha provat amb Docker.

### 2. Desplegar el sistema multiagent

Les ordres següents són comunes a macOS, Linux i Windows.

Construir la imatge Docker i desplegar els tres agents:

```bash
docker build -t agente-demo:multi-agent .
kubectl apply -f k8s/specialized-agents.yaml
kubectl apply -f k8s/supervisor-agent.yaml
```

Desplegar els Collectors d'OpenTelemetry i l'HPA:

```bash
kubectl apply -f k8s/otel-k8s-metrics.yaml
kubectl apply -f k8s/otel-k8s-cluster.yaml
kubectl apply -f k8s/otel-k8s-logs.yaml --dry-run=server
kubectl apply -f k8s/otel-k8s-logs.yaml
kubectl apply -f k8s/flight-agent-hpa.yaml
```

No cal aplicar `k8s/deployment.yaml`, ja que correspon als exemples anteriors. Si el Deployment `agente-demo` encara existeix, es pot deixar amb zero rèpliques.

### 3. Comprovar el desplegament

Esperar que els agents i el Collector de logs estiguin disponibles:

```bash
kubectl rollout status deployment/flight-agent
kubectl rollout status deployment/weather-agent
kubectl rollout status deployment/supervisor-agent
kubectl rollout status daemonset/otel-k8s-logs -n kube-system
```

Comprovar els Pods, l'HPA i els Collectors:

```bash
kubectl get pods
kubectl get hpa
kubectl top pods
kubectl get pods -n kube-system
kubectl logs daemonset/otel-k8s-logs -n kube-system --tail=30
```

### 4. Enviar una petició i obrir Grafana

En una terminal, executar:

```bash
kubectl port-forward service/supervisor-agent 8003:8000
```

Mantenir la terminal oberta, accedir a [Swagger](http://localhost:8003/docs) i enviar una petició al supervisor.

En una altra terminal, iniciar `ollama_monitor.py` amb les instruccions corresponents al sistema operatiu de l'[apartat 9.3](09_ollama_monitoring.md#93-monitorització-dels-recursos-dollama).

Finalment, obrir [Grafana](http://localhost:3000), comprovar que arriben dades a Explore, configurar la correlació entre Loki i Tempo segons l'apartat 8 i importar els quatre dashboards de l'apartat següent.

## 11.2. Exportar i importar dashboards

Els quatre dashboards creats durant la pràctica estan disponibles a la carpeta [dashboards/](../code/src/03-multi-agent-observability/dashboards/). Es poden importar directament a Grafana sense haver de crear els 44 panells manualment.

| Fitxer JSON                               | Font de dades principal |
| ----------------------------------------- | ----------------------- |
| Multi-Agent Kubernetes Observability.json | Tempo                   |
| Kubernetes Infrastructure Monitoring.json | Prometheus              |
| Multi-Agent Kubernetes Logging.json       | Loki                    |
| Ollama Performance Monitoring.json        | Prometheus              |

### Importar un dashboard

1. A Grafana, anar a **Dashboards → New → Import**.
2. Seleccionar el fitxer JSON.
3. Comprovar el nom i les fonts de dades.
4. Completar la importació.

Després d'importar els dashboards, seleccionar un interval recent, per exemple **Last 5 minutes** o **Last 15 minutes**. Al dashboard d'Ollama es recomana un refresc automàtic de 10 s.

Comprovar també els filtres:

- **Observability:** seleccionar una petició per veure la seva traça.
- **Logging:** seleccionar All a Agent i Level. Introduir un Trace ID recent si es vol consultar una petició concreta.
- **Ollama:** seleccionar All a Agent per veure les mètriques de tots els agents.

Si algun panell no mostra dades, revisar les fonts de dades i les variables. Si un JSON no es pot importar, comprovar la compatibilitat amb la versió de Grafana (els originals es van exportar amb Grafana 13.3.0). Els apartats 6–9 expliquen com crear els panells manualment.

### Exportar un dashboard

Guardar els canvis del dashboard, obrir el menú de compartir o exportar i seleccionar l'opció d'exportació en format JSON. Desar el fitxer amb el nom corresponent.

Els JSON guarden els panells i les consultes, però no l'historial de traces, mètriques o logs. Tampoc substitueixen la configuració de les fonts de dades. Per conservar les dades locals, cal mantenir el contenidor LGTM i els seus volums, tenint en compte el període de retenció.

## 11.3. Aturar la pràctica sense perdre la configuració

### Aturar el sistema

Primer, aturar el monitor d'Ollama i els port-forwards amb `Ctrl+C` a les terminals corresponents.

Executar les ordres següents, comunes a macOS, Linux i Windows:

```bash
kubectl scale deployment supervisor-agent flight-agent weather-agent --replicas=0
kubectl get deployments
docker stop grafana-lgtm
ollama stop qwen3.5:9b
ollama ps
```

Això atura els agents i Grafana LGTM i descarrega el model d'Ollama de la memòria, sense eliminar-lo del disc. No s'eliminen els Deployments, els Collectors ni l'HPA. L'HPA es reactiva quan es torna a escalar el Flight Agent a una rèplica.

**macOS i Windows:**

Tancar Docker Desktop i Ollama des de les aplicacions o les icones de la barra de menús o de tasques.

**Linux:**

Si s'han configurat els serveis segons els apartats d'instal·lació, executar:

```bash
sudo systemctl stop ollama
systemctl --user stop docker-desktop
```

Si Ollama s'executa manualment amb `ollama serve`, aturar-lo amb `Ctrl+C`.

No eliminar el contenidor LGTM, les imatges ni els volums si es vol reprendre la pràctica més endavant.

### Reprendre el treball

**macOS i Windows:**

Obrir Docker Desktop i Ollama.

**Linux:**

Si s'utilitzen els serveis anteriors, executar:

```bash
systemctl --user start docker-desktop
sudo systemctl start ollama
```

Si s'utilitza `ollama serve` manualment, tornar a executar-lo en lloc d'iniciar el servei d'Ollama.

**Tots els sistemes:**

Quan Kubernetes i Ollama estiguin disponibles, executar:

```bash
kubectl get nodes
docker start grafana-lgtm
kubectl scale deployment supervisor-agent flight-agent weather-agent --replicas=1
kubectl rollout status deployment/supervisor-agent
kubectl rollout status deployment/flight-agent
kubectl rollout status deployment/weather-agent
kubectl get pods
kubectl get hpa
kubectl top pods
kubectl get pods -n kube-system
```

Tornar a obrir el port-forward:

```bash
kubectl port-forward service/supervisor-agent 8003:8000
```

En una altra terminal, iniciar de nou el monitor d'Ollama segons l'apartat 9.3. Ja es poden enviar peticions i consultar els dashboards.

## 11.4. Problemes habituals i diagnòstic

| Problema                                        | Què cal comprovar?                                                                                         |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `Node NotReady` o error de connexió amb kubectl | Comprovar que Docker Desktop i Kubernetes estan actius i que s'utilitza el context correcte.               |
| `ErrImageNeverPull`                             | Comprovar que la imatge Docker existeix amb `docker image ls` i que el clúster hi té accés.                |
| `CrashLoopBackOff`                              | Consultar `kubectl describe pod` i `kubectl logs` per identificar l'error.                                 |
| El Pod no es connecta a Ollama                  | Comprovar que Ollama està actiu i que el Pod pot accedir a `host.docker.internal:11434`.                   |
| Port-forward desconnectat                       | Tornar a executar l'ordre de port-forward.                                                                 |
| `Metrics API not available`                     | Comprovar Metrics Server (apartat 7.1).                                                                    |
| No hi ha mètriques ni traces a Grafana          | Comprovar Grafana LGTM, els Collectors i la connexió OTLP. Enviar una nova petició.                        |
| Loki mostra `Failed to open file`               | Revisar el fitxer `k8s/otel-k8s-logs.yaml` segons l'apartat 8.1.                                           |
| Trace to logs no mostra resultats               | Revisar el Trace ID, l'interval de temps i la configuració de la correlació Loki–Tempo.                    |
| `No data` en un panell de logs                  | Revisar els filtres Agent i Level i l'interval de temps. Si no hi ha errors, Error Details pot estar buit. |
| `NaN` en una mitjana de Prometheus              | Generar més peticions i ampliar l'interval de temps.                                                       |
| No es veuen els pics de CPU                     | Revisar el pas de la consulta i la freqüència de recopilació.                                              |
| `Namespace kube-system4 not found`              | El namespace correcte és `kube-system`.                                                                    |
| `zsh: bad pattern`                              | Tornar a escriure l'ordre sense caràcters estranys.                                                        |

Per localitzar un problema, comprovar primer els Pods i la connexió amb Ollama. Si l'aplicació funciona, revisar els Collectors d'OpenTelemetry i, finalment, les consultes i els filtres de Grafana.
