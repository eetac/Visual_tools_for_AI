"""Demo API for learning Docker and Kubernetes. This stage runs without an LLM."""
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Demo agent", description="Demo API for deployment on Kubernetes", version="1.0.0")


class ChatRequest(BaseModel):
    mensaje: str


@app.get("/")
def inicio():
    return {"mensaje": "Hello from a Python application", "fase": "Docker and Kubernetes"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest):
    return {"respuesta": f"You entered: {request.mensaje}", "modelo": "demo-sin-llm"}
