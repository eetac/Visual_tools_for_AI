"""API de prueba para aprender Docker y Kubernetes. Todavía no usa un LLM."""
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Agente demo", description="API de prueba para desplegar en Kubernetes", version="1.0.0")


class ChatRequest(BaseModel):
    mensaje: str


@app.get("/")
def inicio():
    return {"mensaje": "Hola desde una aplicación Python", "fase": "Docker y Kubernetes"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest):
    return {"respuesta": f"Has escrito: {request.mensaje}", "modelo": "demo-sin-llm"}
