# 10. Proves de rendiment i resultats

En aquest apartat comprovarem com varia el rendiment de l'aplicació quan augmentem el nombre de rèpliques dels agents, quan el model ja està carregat a Ollama i quan enviem diverses peticions alhora.

## 10.1. Comparativa d'escalat dels agents

Es van enviar vuit peticions de càlcul de vol, amb dues peticions simultànies com a màxim, per comparar el funcionament del Flight Agent amb una i dues rèpliques.

| Mesura                           |   1 rèplica | 2 rèpliques |
| -------------------------------- | ----------: | ----------: |
| Peticions completades            |           8 |           8 |
| Errors                           |           0 |           0 |
| Temps total                      |     41,71 s |     46,87 s |
| Temps mitjà de resposta          |     10,19 s |     11,48 s |
| Throughput (peticions per segon) | 0,192 req/s | 0,171 req/s |

Amb dues rèpliques, Kubernetes va repartir les peticions entre els dos Pods (5 i 3). Tot i això, el rendiment no va millorar. Una possible explicació és que tots els agents utilitzen el mateix servidor Ollama.

## 10.2. Preparar el benchmark d'Ollama

Es faran tres proves amb la mateixa petició i el mateix model (`qwen3.5:9b`):

| Prova               | Què volem comprovar?                                           |
| ------------------- | -------------------------------------------------------------- |
| Cold Start          | Quant tarda a respondre quan el model encara no està carregat. |
| Warm Start          | Quant tarda a respondre quan el model ja està carregat.        |
| Concurrent Requests | Què passa quan enviem dues peticions alhora.                   |

Abans de començar, comprovar que Grafana LGTM i el monitor d'Ollama estan en funcionament, que hi ha una rèplica de cada agent i que el port-forward del supervisor (`localhost:8003`) està actiu. Durant les proves, mantenir obert el dashboard **Ollama Performance Monitoring**.

Des del directori `code/src/03-multi-agent-observability/`, executar:

```bash
kubectl get deployments
kubectl get hpa
ollama ps
```

### Preparar les peticions

Seguir només les instruccions del sistema operatiu que s'estigui utilitzant, tant en la preparació com en cadascuna de les tres proves.

Es farà servir la mateixa petició en totes les proves:

> Calcula el tiempo de vuelo para 480 NM a 320 nudos y consulta la meteorología de LEBL.

La resposta esperada és un temps de vol de 90 minuts i la meteorologia simulada de Barcelona.

#### macOS i Linux (zsh/bash)

Crear una carpeta per desar els resultats:

```bash
mkdir -p benchmark-ollama
```

Copiar la funció següent a la terminal i mantenir-la oberta durant les proves:

```bash
run_test() {
  echo "Test: $1"
  date "+%Y-%m-%d %H:%M:%S"
  curl -sS --max-time 180 \
    -X POST http://localhost:8003/chat \
    -H 'Content-Type: application/json' \
    -d '{"mensaje":"Calcula el tiempo de vuelo para 480 NM a 320 nudos y consulta la meteorología de LEBL."}' \
    -o "benchmark-ollama/$1.json" \
    -w "HTTP: %{http_code}\nTotal response time: %{time_total} s\n" \
    | tee "benchmark-ollama/$1.txt"
}
```

Aquesta funció envia una petició al supervisor i desa la resposta i el temps total.

#### Windows (PowerShell 7)

```powershell
New-Item -ItemType Directory -Force benchmark-ollama | Out-Null
```

Utilitzar el fitxer `benchmark_ollama.py` inclòs a l'exemple 3, amb l'entorn virtual preparat a l'[apartat 9.3](09_ollama_monitoring.md). Cal tenir `curl.exe` disponible. No cal copiar la funció de macOS/Linux.

El programa també es pot utilitzar a macOS i Linux amb l'entorn virtual actiu (`python benchmark_ollama.py`).

### Prova 1 — Cold Start

Descarregar el model de la memòria sense eliminar-lo del disc. Comprovar amb `ollama ps` que ja no apareix i deixar que el monitor reculli almenys una mostra sense el model abans d'enviar la petició.

#### macOS i Linux (zsh/bash)

```bash
ollama stop qwen3.5:9b
ollama ps
# Confirmar que el model no està carregat i esperar una mostra del monitor.
run_test cold_start
python3 -m json.tool benchmark-ollama/cold_start.json
ollama ps
```

#### Windows (PowerShell 7)

```powershell
ollama stop qwen3.5:9b
ollama ps
# Confirmar que el model no està carregat i esperar una mostra del monitor.
.\.venv\Scripts\python.exe benchmark_ollama.py cold_start
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/cold_start.json
ollama ps
```

En aquesta prova, Ollama ha de tornar a carregar el model abans de generar la resposta.

### Prova 2 — Warm Start

Repetir la mateixa petició mentre el model continua carregat a la memòria.

#### macOS i Linux (zsh/bash)

```bash
ollama ps
run_test warm_start
python3 -m json.tool benchmark-ollama/warm_start.json
```

#### Windows (PowerShell 7)

```powershell
ollama ps
.\.venv\Scripts\python.exe benchmark_ollama.py warm_start
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/warm_start.json
```

Així podem observar si tenir el model carregat redueix el temps de resposta.

### Prova 3 — Concurrent Requests

Amb el model encara carregat, enviar dues peticions alhora i comparar el temps de cadascuna amb el temps total de les dues.

#### macOS i Linux (zsh/bash)

```bash
ollama ps
time (
  run_test concurrent_1 &
  run_test concurrent_2 &
  wait
)
cat benchmark-ollama/concurrent_1.txt
cat benchmark-ollama/concurrent_2.txt
python3 -m json.tool benchmark-ollama/concurrent_1.json
python3 -m json.tool benchmark-ollama/concurrent_2.json
kubectl get deployments
kubectl get hpa
```

#### Windows (PowerShell 7)

```powershell
ollama ps
.\.venv\Scripts\python.exe benchmark_ollama.py concurrent
Get-Content benchmark-ollama/concurrent_1.txt
Get-Content benchmark-ollama/concurrent_2.txt
Get-Content benchmark-ollama/concurrent_wall.txt
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/concurrent_1.json
.\.venv\Scripts\python.exe -m json.tool benchmark-ollama/concurrent_2.json
kubectl get deployments
kubectl get hpa
```

Enviar dues peticions alhora no significa necessàriament que Ollama executi les dues inferències en paral·lel.

En totes les proves, comprovar que la resposta és correcta, que el codi HTTP és 200 i que les dues delegacions retornen `ok=true`. Els temps mesurats corresponen a la petició completa al supervisor, no a una única crida al model.

## 10.3. Consultar els resultats per Trace ID

Anotar l'hora d'inici i el Trace ID de cada petició. A Grafana podem consultar:

- **Tempo:** el recorregut de la petició pels agents i el temps de cada operació.

- **Loki:** els temps de càrrega, avaluació del prompt i generació del model.

- **Prometheus:** l'evolució de la CPU, la memòria i les mètriques d'inferència.

A Grafana → Explore → Loki, utilitzar la consulta següent i substituir el Trace ID pel de la petició que es vol analitzar:

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
```

**Consulta opcional: mostrar només els temps i la velocitat de generació**

```logql
{service_name=~".+-agent"}
| json | __error__="" | event="llm_completed"
| trace_id="SUBSTITUIR_PEL_TRACE_ID"
| line_format "{{.service_name}} | Load: {{.load_duration_ms}} ms | Prompt: {{.prompt_eval_duration_ms}} ms | Generation: {{.eval_duration_ms}} ms | Speed: {{.generation_tokens_per_second}} tok/s"
```

Seleccionar a Grafana un interval de temps que inclogui les quatre peticions. Per comparar peticions individuals, utilitzar el Trace ID de cadascuna.

## 10.4. Resultats obtinguts

Totes les peticions es van completar correctament: els agents van calcular 90 minuts de vol i van retornar les dades meteorològiques simulades de Barcelona. Es va utilitzar el mateix model i els mateixos tres Pods.

| Prova        | Hora d'inici | Temps de resposta | HTTP |
| ------------ | ------------ | ----------------: | ---: |
| Cold Start   | 10:50:58     |           17.16 s |  200 |
| Warm Start   | 10:52:00     |           12.72 s |  200 |
| Concurrent 1 | 10:52:45     |           19.51 s |  200 |
| Concurrent 2 | 10:52:45     |           24.46 s |  200 |

Les dues peticions concurrents es van completar en un temps conjunt de 24.50 s.

![Comparació dels temps totals de resposta mesurats amb curl.](img/benchmark.png)

**Interpretació dels resultats**

- **Cold Start i Warm Start:** amb el model ja carregat, el temps de resposta es redueix un 25.88 % (4.44 s menys).

- **Concurrent Requests:** el temps mitjà de resposta augmenta fins a 21.98 s, aproximadament un 73 % més que en el Warm Start.

- **Throughput:** passa de 0.0786 req/s amb una petició warm a 0.0816 req/s amb dues peticions concurrents. Es completen lleugerament més peticions per segon, però cadascuna tarda més a respondre.

**Trace IDs de les proves originals**

| Prova        | Trace ID                           |
| ------------ | ---------------------------------- |
| Cold         | `9a8177c67287c1a98f33fac214561eea` |
| Warm         | `37c030b17891627a1b15f60ce786a29c` |
| Concurrent 1 | `161fa5ba9ec7729ae90f64cf3f859219` |
| Concurrent 2 | `cada3c0bfbc2c720fc14d5c4b24a5aa5` |

Aquests identificadors corresponen a la instal·lació original i poden no estar disponibles en una altra instal·lació.

### Observació a Grafana

![Dashboard de traces durant l'activitat de les proves.](img/benchmark-traces.png)

El dashboard mostra sis peticions, 36 crides al LLM i 22860 tokens en total. El supervisor és l'agent que consumeix més tokens. La captura inclou també altres peticions, no només les quatre del benchmark.

Durant la monitorització d'Ollama es va observar una velocitat d'uns 41 tokens/s, pics de CPU pròxims al 70 % i una mida del model carregat de 4.44 GiB. La gràfica de memòria permet veure quan es carrega i es descarrega el model. Al final de les proves, el Flight Agent continuava amb una rèplica i l'HPA indicava un 4 % de CPU, per sota de l'objectiu del 50 %.

Les mesures d'infraestructura d'un interval anterior no es poden utilitzar per comparar directament la CPU o la memòria de les tres condicions del benchmark.

### Conclusions

Les proves mostren que tenir el model carregat a Ollama pot reduir el temps de resposta. En canvi, enviar diverses peticions alhora o augmentar el nombre de rèpliques dels agents no garanteix una millora del rendiment.

Una possible explicació és que els agents comparteixen un mateix servidor d'inferència, que pot convertir-se en un coll d'ampolla.
