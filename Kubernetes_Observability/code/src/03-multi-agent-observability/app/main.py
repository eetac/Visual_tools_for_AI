"""API HTTP que ejecuta un agente de IA dentro de un Pod."""
import logging
import socket

from fastapi import FastAPI, HTTPException
from langchain_core.messages import ToolMessage
from pydantic import BaseModel, Field

from app.agent import MODEL, agent

app = FastAPI(title="Agente IA en Kubernetes", version="2.0.0")
logger = logging.getLogger("uvicorn.error")


class ChatRequest(BaseModel):
    mensaje: str = Field(min_length=1, max_length=4000)


@app.get("/")
def inicio():
    return {"mensaje": "Agente IA con LangGraph y Ollama", "modelo": MODEL, "pod": socket.gethostname()}


@app.get("/health")
def health():
    # Solo salud del servidor API, no depende del LLM externo.
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest):
    print("[AGENT] Nueva petición", flush=True)
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": request.mensaje}]},
            config={"recursion_limit": 12},
        )
    except Exception as exc:
        logger.exception("Fallo durante la ejecución del agente")
        raise HTTPException(status_code=502, detail="El agente no pudo completar la petición. Consulta kubectl logs.") from exc
    messages = result["messages"]
    tools = [m.name for m in messages if isinstance(m, ToolMessage)]
    print(f"[AGENT] Herramientas ejecutadas: {tools}", flush=True)
    return {"respuesta": messages[-1].content, "modelo": MODEL, "herramientas": tools, "pod": socket.gethostname()}
