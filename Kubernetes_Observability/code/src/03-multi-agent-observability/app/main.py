"""HTTP API that runs an AI agent inside a Pod."""
import logging
import socket

from fastapi import FastAPI, HTTPException
from langchain_core.messages import ToolMessage
from pydantic import BaseModel, Field

from app.agent import MODEL, agent

app = FastAPI(title="AI agent on Kubernetes", version="2.0.0")
logger = logging.getLogger("uvicorn.error")


class ChatRequest(BaseModel):
    mensaje: str = Field(min_length=1, max_length=4000)


@app.get("/")
def inicio():
    return {"mensaje": "AI agent with LangGraph and Ollama", "modelo": MODEL, "pod": socket.gethostname()}


@app.get("/health")
def health():
    # Check only the API server's health, independently of the external LLM.
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest):
    print("[AGENT] New request", flush=True)
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": request.mensaje}]},
            config={"recursion_limit": 12},
        )
    except Exception as exc:
        logger.exception("Agent execution failed")
        raise HTTPException(status_code=502, detail="The agent could not complete the request. Check kubectl logs.") from exc
    messages = result["messages"]
    tools = [m.name for m in messages if isinstance(m, ToolMessage)]
    print(f"[AGENT] Tools executed: {tools}", flush=True)
    return {"respuesta": messages[-1].content, "modelo": MODEL, "herramientas": tools, "pod": socket.gethostname()}
