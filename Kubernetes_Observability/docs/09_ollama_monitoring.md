# 9. Monitorització del servidor Ollama i de les inferències

## 9.1. Què volem monitoritzar?

Els agents s'executen a Kubernetes, però el model d'IA s'executa a Ollama, fora del clúster. Per això, les mètriques dels Pods no ens mostren tots els recursos que consumeix l'aplicació.

En aquest apartat monitoritzarem dues coses:

- **Recursos d'Ollama:** CPU, memòria i models carregats.
- **Rendiment del model:** temps de resposta, temps de càrrega i velocitat de generació de tokens.

Les dades s'envien amb OpenTelemetry a Prometheus i es visualitzen a Grafana.

## 9.2. Consultar l'API d'Ollama

Primer, comprovar que Ollama està disponible i quins models tenim instal·lats o carregats en memòria.

**Tots els sistemes:**

```bash
ollama --version
ollama list
ollama ps
```

També podem obtenir aquesta informació en format JSON mitjançant l'API d'Ollama.

**macOS i Linux:**

```bash
curl -sS http://localhost:11434/api/ps | python3 -m json.tool
```

**Windows (PowerShell 7):**

```powershell
Invoke-RestMethod http://localhost:11434/api/ps | ConvertTo-Json -Depth 20
```

Si `models` està buit, Ollama està disponible però no té cap model carregat.

<details>
<summary>Consultar els processos d'Ollama des de la terminal (opcional)</summary>

**macOS:**

```bash
ps -axo pid,pcpu,rss,comm | grep -i ollama
```

**Linux:**

```bash
ps -eo pid,pcpu,rss,comm,args | grep -Ei '[o]llama|[l]lama-server'
```

**Windows (PowerShell 7):**

```powershell
Get-Process | Where-Object { $_.ProcessName -match 'ollama|llama-server' } |
  Select-Object Id, ProcessName, CPU, WorkingSet64
```

A PowerShell, `CPU` és el temps acumulat de CPU en segons, no un percentatge.

</details>

### Provar una inferència

Enviar una pregunta directament a Ollama permet veure quants tokens genera i quant tarda a respondre.

**macOS i Linux:**

```bash
curl -sS http://localhost:11434/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3.5:9b","messages":[{"role":"user","content":"Explica brevemente qué es el sistema ADS-B."}],"stream":false,"keep_alive":"10m"}' \
  | python3 -m json.tool
```

**Windows (PowerShell 7):**

```powershell
$body = @{
  model = 'qwen3.5:9b'
  messages = @(@{role='user'; content='Explica brevemente qué es el sistema ADS-B.'})
  stream = $false
  keep_alive = '10m'
} | ConvertTo-Json -Depth 10
Invoke-RestMethod -Uri http://localhost:11434/api/chat -Method Post `
  -ContentType 'application/json; charset=utf-8' -Body $body |
  ConvertTo-Json -Depth 20
```

El paràmetre `stream: false` retorna la resposta completa i `keep_alive: 10m` manté el model carregat durant deu minuts. Aquesta petició no passa pels agents.

| Camp de l'API          | Significat                          |
| ---------------------- | ----------------------------------- |
| `total_duration`       | Temps total de la inferència.       |
| `load_duration`        | Temps de càrrega del model.         |
| `prompt_eval_count`    | Tokens d'entrada.                   |
| `prompt_eval_duration` | Temps de processament de l'entrada. |
| `eval_count`           | Tokens generats.                    |
| `eval_duration`        | Temps de generació.                 |

Ollama retorna els temps en nanosegons. Per passar-los a segons es divideix per 10⁹. La velocitat de generació es calcula dividint els tokens generats pel temps de generació en segons.

En una prova directa es van generar 733 tokens a uns 40 tokens/s, amb una durada total de 22,58 s. Aquesta prova utilitzava un context i una configuració de raonament diferents dels agents, per això no es compara directament amb les proves del sistema multiagent.

## 9.3. Monitorització dels recursos d'Ollama

El fitxer `ollama_monitor.py` s'executa al mateix ordinador que Ollama, fora de Kubernetes. Cada cinc segons consulta els processos del sistema i els models carregats. No fa peticions al model, només recull dades.

```mermaid
flowchart TD
    A["Processos del sistema host<br/>ps (macOS) / psutil (Linux i Windows)"]
    B["Ollama API<br/>GET /api/ps"]
    A -->|Cada 5 s| C
    B -->|Cada 5 s| C
    C["ollama_monitor.py<br/>OpenTelemetry SDK"]
    C -->|OTLP HTTP /v1/metrics| D["OpenTelemetry Collector<br/>Grafana LGTM - Port 4318"]
    D --> E["Prometheus<br/>Mètriques"]
    E --> F["Grafana - Port 3000<br/>Ollama Performance Monitoring"]
```

### Executar el monitor

Amb Ollama i Grafana LGTM en funcionament, situar-se al directori `code/src/03-multi-agent-observability/`. Crear l'entorn virtual si encara no existeix i instal·lar les dependències (Python 3.12).

**macOS i Linux:**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-host.txt
python -m pip check
python ollama_monitor.py
```

**Windows (PowerShell 7):**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-host.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe ollama_monitor.py
```

Deixar aquesta terminal oberta mentre es fan les proves. El monitor consulta Ollama al port `11434` i envia les mètriques al port `4318`. Si Ollama s'executa dins de WSL o d'un contenidor, cal executar el monitor on pugui accedir als seus processos i adaptar l'endpoint de telemetria.

### Comprovar les mètriques a Grafana

Obrir [Grafana](http://localhost:3000) → **Explore → Prometheus**, introduir la consulta següent i seleccionar `Last 5 minutes`:

```promql
{__name__=~"ollama_host_.*"}
```

Aquesta consulta permet comprovar si arriben les mètriques. Per veure els valors correctament, consultar-les per separat.

| Mètrica                                   | Significat                                   |
| ----------------------------------------- | -------------------------------------------- |
| `ollama_host_up`                          | Estat de l'API: 1 activa, 0 no respon.       |
| `ollama_host_process_scan_up`             | Estat de la lectura dels processos.          |
| `ollama_host_process_count`               | Nombre de processos detectats.               |
| `ollama_host_cpu_percent`                 | Consum de CPU dels processos.                |
| `ollama_host_rss_bytes`                   | Memòria resident dels processos.             |
| `ollama_host_loaded_models`               | Nombre de models carregats.                  |
| `ollama_host_model_memory_bytes`          | Memòria reportada dels models carregats.     |
| `ollama_host_model_vram_bytes`            | Memòria reportada per a GPU.                 |
| `ollama_host_target_model_loaded`         | Indica si el model configurat està carregat. |
| `ollama_host_target_model_context_tokens` | Longitud del context del model.              |

> **Important:** la CPU pot superar el 100 % si es fan servir diversos nuclis. No s'han de sumar la memòria dels processos i la del model, perquè es poden solapar. El monitor no mesura l'activitat real de la GPU. Si no arriben dades, no s'ha d'interpretar com un consum de zero.

## 9.4. Monitorització del rendiment de les inferències

A més dels recursos, volem saber quant tarda el model a generar cada resposta. El fitxer `app/telemetry.py` recull aquesta informació després de cada crida a Ollama i l'envia a Grafana mitjançant OpenTelemetry.

Aquestes dades també s'inclouen a les traces de Tempo i als logs de Loki.

| Mètrica                                         | Significat                         |
| ----------------------------------------------- | ---------------------------------- |
| `ollama_inference_total_seconds`                | Temps total d'inferència.          |
| `ollama_inference_load_seconds`                 | Temps de càrrega del model.        |
| `ollama_inference_prompt_seconds`               | Temps de processament del prompt.  |
| `ollama_inference_generation_seconds`           | Temps de generació de la resposta. |
| `ollama_inference_generation_tokens_per_second` | Tokens generats per segon.         |

Les mètriques són histogrammes. Prometheus mostra els sufixos `_count` (nombre de mesures), `_sum` (suma dels valors) i `_bucket` (distribució dels valors). Per calcular una mitjana utilitzarem principalment `_sum` i `_count`.

La instrumentació ja està incorporada a l'exemple 3. Si s'ha seguit l'[apartat 5.2](05_multi_agent.md#52-fitxers-i-desplegament), no cal modificar el codi ni tornar a construir la imatge Docker.

### Comprovar les mètriques

Fer una petició al Supervisor Agent des de [Swagger](http://localhost:8003/docs), a `POST /chat`:

```json
{
  "mensaje": "Calcula el tiempo de vuelo para 480 NM a 320 nudos y consulta la meteorología de LEBL."
}
```

A **Grafana → Explore → Prometheus**, executar:

```promql
{__name__=~"ollama_inference_.*"}
```

Per veure el nombre d'inferències registrades per agent:

```promql
sum by (service_name) (ollama_inference_total_seconds_count)
```

Per veure el temps mitjà acumulat d'inferència per agent:

```promql
sum by (service_name) (ollama_inference_total_seconds_sum)
/
sum by (service_name) (ollama_inference_total_seconds_count)
```

També es poden consultar els temps de cada inferència a **Explore → Loki**:

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
```

Els logs inclouen les durades en mil·lisegons i la velocitat en tokens/s. Si falten metadades d'Ollama, no es registren durades inventades. A Tempo es poden consultar els atributs `ollama.*` dels spans `llm.chat`.

<details>
<summary>Actualitzar els agents si es modifica el codi (opcional)</summary>

Des del directori de l'exemple 3:

```bash
docker build -t agente-demo:multi-agent-update .
kubectl set image deployment/flight-agent api=agente-demo:multi-agent-update
kubectl set image deployment/weather-agent api=agente-demo:multi-agent-update
kubectl set image deployment/supervisor-agent api=agente-demo:multi-agent-update
kubectl rollout status deployment/flight-agent
kubectl rollout status deployment/weather-agent
kubectl rollout status deployment/supervisor-agent
```

Si es vol mantenir el canvi en futurs desplegaments, actualitzar també les etiquetes dels manifests. En substituir els Pods, els comptadors es reinicien i pot caldre tornar a obrir el port-forward. Conservar la imatge anterior permet recuperar-la si hi ha problemes.

</details>

## 9.5. Dashboard 4 — Ollama Performance Monitoring

Es pot importar directament el [dashboard JSON](../code/src/03-multi-agent-observability/dashboards/Ollama%20Performance%20Monitoring.json) o crear-lo manualment amb les consultes següents.

### Configuració del dashboard

| Paràmetre                   | Valor                         |
| --------------------------- | ----------------------------- |
| Nom                         | Ollama Performance Monitoring |
| Font de dades               | Prometheus                    |
| Interval de temps recomanat | Last 15 minutes               |
| Refresc recomanat           | 10s                           |

Crear una variable de tipus **Custom** anomenada `Agent`, amb les opcions `supervisor-agent,flight-agent,weather-agent`. Activar **Multi-value** i **Include All option**, amb `.+-agent` com a Custom all value. Seleccionar `All` per veure els tres agents.

La variable només filtra les inferències. Els recursos d'Ollama són compartits pels tres agents.

### Panells del dashboard

| Panell                                     | Què mostra                                | Visualització / unitat  |
| ------------------------------------------ | ----------------------------------------- | ----------------------- |
| 1. Ollama Status                           | Si Ollama respon.                         | Stat / Online o Offline |
| 2. Loaded Models                           | Nombre de models carregats.               | Stat / enter            |
| 3. Average Inference Time                  | Temps mitjà per inferència.               | Stat / s                |
| 4. Average Generation Speed                | Velocitat mitjana de generació.           | Stat / tok/s            |
| 5. Ollama CPU Usage                        | Evolució del consum de CPU.               | Time series / %         |
| 6. Ollama Memory Usage                     | Evolució del consum de memòria.           | Time series / bytes IEC |
| 7. Average Inference Time by Agent (5 min) | Temps mitjà per agent.                    | Time series / s         |
| 8. Generation Speed by Agent (5 min)       | Velocitat mitjana per agent.              | Time series / tok/s     |
| 9. Average Model Load Time                 | Temps mitjà de càrrega del model.         | Stat / s                |
| 10. Average Prompt Evaluation Time         | Temps mitjà de processament de l'entrada. | Stat / s                |
| 11. Average Token Generation Time          | Temps mitjà de generació.                 | Stat / s                |
| 12. Loaded Model Memory                    | Memòria reportada dels models carregats.  | Stat / bytes IEC        |
| 13. Inference Calls by Agent               | Recompte estimat d'inferències per agent. | Bar gauge / enter       |

Els panells Stat i Bar gauge utilitzen consultes Instant, mentre que els Time series utilitzen consultes Range. Utilitzar dos decimals per als temps i les velocitats, i `suffix: tok/s` per als tokens per segon. Els Stats utilitzen Last (not null) i Graph mode None, excepte Loaded Model Memory (Area).

<details>
<summary>Consultes PromQL i configuració dels 13 panells (creació manual)</summary>

També es poden trobar les consultes a [code/snippets/04_promql_ollama.md](../code/snippets/04_promql_ollama.md).

**1. Ollama Status**

```promql
ollama_host_up
```

Value mappings: `1 = Online` (verd), `0 = Offline` (vermell). No value: `No monitoring data`.

**2. Loaded Models**

```promql
ollama_host_loaded_models
```

Color blau, 0 decimals.

**3. Average Inference Time**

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

Unitat segons, 2 decimals.

**4. Average Generation Speed**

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

Unitat `suffix: tok/s`, 2 decimals. És la mitjana de les velocitats individuals.

**5. Ollama CPU Usage**

```promql
ollama_host_cpu_percent
```

Llegenda `CPU Usage`. Min step i Min interval: `5s`. Línia de 2 px, farcit del 20 %. Mínim 0, sense màxim fix.

**6. Ollama Memory Usage**

```promql
ollama_host_rss_bytes
```

```promql
ollama_host_model_memory_bytes
```

Llegendes `Process Memory (RSS)` i `Model Memory`. Min step: `5s` a les dues consultes. Farcit del 15 %. No apilar les sèries.

**7. Average Inference Time by Agent (5 min)**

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

Llegenda `{{service_name}}`, farcit del 15 %. Mitjana dels últims cinc minuts.

**8. Generation Speed by Agent (5 min)**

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

Llegenda `{{service_name}}`, farcit del 5 %. Mitjana dels últims cinc minuts.

**9. Average Model Load Time**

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

Color blau, 2 decimals.

**10. Average Prompt Evaluation Time**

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

Color groc, 2 decimals.

**11. Average Token Generation Time**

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

Color verd, 2 decimals.

**12. Loaded Model Memory**

```promql
ollama_host_model_memory_bytes
```

Color lila, 2 decimals, Graph mode Area.

**13. Inference Calls by Agent**

```promql
sum by (service_name) (
  increase(ollama_inference_total_seconds_count{
    service_name=~"${Agent:regex}"
  }[$__range])
)
```

Llegenda `{{service_name}}`. Orientació horitzontal, Basic, color blau, mínim 0 i 0 decimals. El recompte amb `increase()` és aproximat.

Per als Time series, utilitzar línies de 2 px, mínim 0 i no connectar valors nuls. `increase()` calcula increments dins de l'interval seleccionat i `rate()` permet obtenir mitjanes mòbils. Les mitjanes de càrrega, prompt i generació només es poden comparar directament amb el temps total si es basen en les mateixes inferències i el mateix interval.

</details>

### Resultats

Fer diverses peticions al supervisor i observar els canvis a les gràfiques. Si apareix `No data` o `NaN`, generar més peticions i comprovar que les mètriques arriben. No s'han de substituir les dades absents per zeros.

![Dashboard d'Ollama: estat, CPU i memòria durant les proves.](img/ollama_recursos.png)

![Dashboard d'Ollama: temps d'inferència, velocitat i etapes.](img/ollama-detall.png)

Durant les proves es va observar una velocitat mitjana de 41,71 tokens/s. Les gràfiques mostren com augmenta la memòria quan es carrega el model i com es manté carregat després de respondre.

En acabar, guardar i exportar `Ollama Performance Monitoring.json`. A l'apartat següent es comparen els temps de resposta amb el model carregat, descarregat i amb peticions simultànies.
