"""Agente de ejemplo: LangChain crea y ejecuta un grafo LangGraph."""
import os
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_ollama import ChatOllama

MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434")


@tool
def calculate_flight_time(distance_nm: float, speed_kt: float) -> dict:
    """Calcula el tiempo de vuelo teórico en minutos con distancia en NM y velocidad respecto al suelo en nudos."""
    if distance_nm < 0 or speed_kt <= 0:
        return {"error": "La distancia debe ser no negativa y la velocidad positiva."}
    minutes = distance_nm / speed_kt * 60
    print(f"[TOOL EXECUTED] calculate_flight_time: {distance_nm} NM, {speed_kt} kt -> {minutes:.2f} min", flush=True)
    return {"flight_time_minutes": round(minutes, 2)}


llm = ChatOllama(model=MODEL, base_url=BASE_URL, temperature=0, num_ctx=4096, reasoning=False, client_kwargs={"timeout": 180.0})
agent = create_agent(
    model=llm,
    tools=[calculate_flight_time],
    system_prompt=(
        "Eres un asistente educativo de aviación. Responde en el idioma del usuario. "
        "Para calcular tiempos de vuelo, utiliza siempre calculate_flight_time si "
        "tienes distancia en millas náuticas y velocidad respecto al suelo en nudos. "
        "Si faltan datos, pídelos. No inventes datos. Para otras preguntas responde directamente. "
        "No presentes los cálculos como planificación operacional real."
    ),
)
