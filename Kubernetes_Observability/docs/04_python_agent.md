# 4. Aplicació Python i primer agent d'IA

## 4.1. Exemple 1: API Python sense model de llenguatge

Abans d'introduir el LLM, es prepara una API de prova amb FastAPI. El codi original es troba a `code/src/01-python-demo/`. El fitxer `app/main.py` defineix `GET /`, `GET /health` i `POST /chat`. En aquest primer exemple `/chat` retorna un eco del text de l'usuari, no executa cap model ni cap eina.

El Dockerfile utilitzat al llarg de la pràctica és el següent:

```dockerfile
FROM python:3.12-slim
WORKDIR /code
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

La imatge base és Python 3.12 en una variant reduïda. Primer es copien i s'instal·len les dependències, i després es copia el codi de l'aplicació. L'ordre final executa Uvicorn al port 8000 i escolta a totes les interfícies del contenidor. `EXPOSE` documenta el port, però no el publica automàticament al PC.

Des de l'arrel de la carpeta `Kubernetes_Observability/`, entrar al directori de l'exemple 1:

```bash
cd code/src/01-python-demo
docker build -t agente-demo:python .
kubectl apply -f k8s/deployment.yaml
kubectl rollout status deployment/agente-demo
kubectl get pods
kubectl get services
kubectl port-forward service/agente-demo 8001:8000
```

En una segona terminal:

**macOS i Linux (zsh/bash)**

```bash
curl http://localhost:8001/health
curl -s -X POST http://localhost:8001/chat \
  -H 'Content-Type: application/json' \
  -d '{"mensaje":"Hola"}' | python3 -m json.tool
```

**Windows (PowerShell 7)**

```powershell
Invoke-RestMethod http://localhost:8001/health
$body = @{ mensaje = 'Hola' } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8001/chat -Method Post `
  -ContentType 'application/json; charset=utf-8' -Body $body |
  ConvertTo-Json -Depth 20
```

També es pot obrir <http://localhost:8001/docs>, seleccionar `POST /chat`, clicar **Try it out**, introduir el JSON (substituir string per la petició que es vulgui fer) i executar la petició. Swagger és una interfície generada per FastAPI a partir de la definició de l'API.

El manifest conté un Deployment i un Service. El Deployment selecciona la imatge `agente-demo:python`.

## 4.2. Exemple 2: Primer agent amb LangChain i LangGraph

El segon exemple incorpora `app/agent.py`. LangChain proporciona `ChatOllama` per comunicar-se amb el model i `create_agent` per construir un agent que s'executa sobre LangGraph. **Se suposa que ja es té instal·lat Ollama, si no és el cas, instal·lar-ho abans de continuar.** Es pot consultar la [guia d'instal·lació d'Ollama per a macOS, Linux i Windows](04_annex_installacio_ollama.md).

Una **eina** és una funció Python que l'agent pot seleccionar i executar amb arguments estructurats. L'LLM decideix si necessita l'eina i genera la resposta final. Python executa l'operació determinista.

La funció `calculate_flight_time` calcula el temps de vol teòric. Amb distància D en milles nàutiques i velocitat respecte al sòl V en nusos, el temps en minuts és `t = 60·D/V`. Per a D = 480 NM i V = 320 kt, el resultat és 90 minuts. Es valida que la distància no sigui negativa i la velocitat sigui positiva.

El flux és el següent:

![Flux de l'agent amb eina: usuari, FastAPI, agent LangChain/LangGraph, LLM Ollama, calculate_flight_time i resposta final.](img/flux-agent-eina.png)

El model està configurat amb temperatura 0, `num_ctx=4096` i `reasoning=False` en el codi. La temperatura 0 afavoreix resultats consistents però no garanteix respostes idèntiques en totes les execucions. Cada petició és independent, no es manté una memòria de conversa entre peticions HTTP.

Aturar el port-forward anterior (Ctr + C). Si la terminal encara és a `code/src/01-python-demo/`, executar `cd ../../..` per tornar a l'arrel `Kubernetes_Observability/`. Des d'aquesta arrel, entrar a `code/src/02-agent-demo/`. Construir i desplegar:

**macOS i Linux (zsh/bash)**

```bash
cd code/src/02-agent-demo
docker build -t agente-demo:single-agent .
kubectl apply -f k8s/deployment.yaml
kubectl rollout status deployment/agente-demo
kubectl exec deployment/agente-demo -- python -c \
  'import urllib.request; print(urllib.request.urlopen("http://host.docker.internal:11434/api/tags", timeout=10).read().decode())'
kubectl port-forward service/agente-demo 8001:8000
```

**Windows (PowerShell 7)**

```powershell
cd code/src/02-agent-demo
docker build -t agente-demo:single-agent .
kubectl apply -f k8s/deployment.yaml
kubectl rollout status deployment/agente-demo
$code = @'
import urllib.request
url = "http://host.docker.internal:11434/api/tags"
print(urllib.request.urlopen(url, timeout=10).read().decode())
'@
$code | kubectl exec -i deployment/agente-demo -- python -
kubectl port-forward service/agente-demo 8001:8000
```

La resposta de `POST /chat` a la petició següent ha d'incloure el resultat de 90 minuts i l'eina `calculate_flight_time` al camp `herramientas`. Si no apareix l'eina, el model ha respost sense utilitzar-la i cal revisar el comportament.

```json
{
  "mensaje": "Calcula con tu herramienta el tiempo de vuelo para 480 NM a 320 nudos de velocidad respecto al suelo."
}
```

Es poden consultar els logs amb `kubectl logs deployment/agente-demo --tail=50`. En acabar, aturar el port-forward i deixar aquest exemple a zero rèpliques per no consumir recursos quan es desplegui el sistema multiagent:

```bash
kubectl scale deployment agente-demo --replicas=0
```
