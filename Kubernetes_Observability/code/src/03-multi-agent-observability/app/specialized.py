"""API compartida por dos agentes especializados, seleccionados por AGENT_ROLE."""
import logging
import os
import socket
from time import perf_counter

from fastapi import FastAPI, HTTPException
from langchain.agents import create_agent
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field
from app.logging_config import log_event
from app.telemetry import configure_telemetry, current_trace_id, trace_model, trace_tool

MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434")
ROLE = os.getenv("AGENT_ROLE", "flight")


@tool
def calculate_flight_time(distance_nm: float, speed_kt: float) -> dict:
    """Calcula el tiempo de vuelo en minutos con distancia NM y velocidad respecto al suelo en nudos."""
    if distance_nm < 0 or speed_kt <= 0:
        return {"error": "Distancia no negativa y velocidad positiva requeridas."}
    minutes = round(distance_nm / speed_kt * 60, 2)
    log_event(logging.INFO, "flight_time_calculated", "Tiempo de vuelo calculado",
              tool="calculate_flight_time", distance_nm=distance_nm, speed_kt=speed_kt,
              flight_time_minutes=minutes)
    return {"flight_time_minutes": minutes}


# Datos inventados exclusivamente para la práctica. No representan tiempo real.
WEATHER = {
    "LEBL": {"airport": "Barcelona", "temperature_c": 21, "wind_kt": 12, "conditions": "Despejado"},
    "LEMD": {"airport": "Madrid", "temperature_c": 18, "wind_kt": 8, "conditions": "Parcialmente nublado"},
    "LFPG": {"airport": "París Charles de Gaulle", "temperature_c": 12, "wind_kt": 15, "conditions": "Lluvia"},
}


@tool
def get_weather(icao: str) -> dict:
    """Consulta meteorología SIMULADA por código ICAO de aeropuerto: LEBL, LEMD o LFPG."""
    icao = icao.strip().upper()
    log_event(logging.INFO, "simulated_weather_lookup", "Consulta de meteorología simulada",
              tool="get_weather", icao=icao, simulated=True)
    if icao not in WEATHER:
        return {"simulated": True, "error": f"Sin datos de prueba para {icao}", "available_icao": list(WEATHER)}
    return {"simulated": True, "icao": icao, **WEATHER[icao]}


CONFIG = {
    "flight": {
        "tools": [calculate_flight_time],
        "prompt": (
            "Eres Flight Agent, especialista educativo en tiempos de vuelo. "
            "Utiliza calculate_flight_time siempre que se solicite un cálculo y dispongas "
            "de distancia NM y velocidad respecto al suelo en nudos. Pide los datos que falten. "
            "No inventes datos ni presentes resultados como planificación operacional. "
            "Si solicitan meteorología, indica que no es tu especialidad y que existe Weather Agent. "
            "Responde en el idioma del usuario."
        ),
    },
    "weather": {
        "tools": [get_weather],
        "prompt": (
            "Eres Weather Agent, especialista en meteorología SIMULADA de aeropuertos. "
            "Utiliza get_weather para consultas meteorológicas, identifica el ICAO o pídelo si es ambiguo. "
            "Indica siempre que los datos son ficticios, no meteorología real y no aptos para uso operacional. "
            "Si la herramienta no tiene datos, no inventes otros. "
            "Si solicitan cálculos de vuelo, indica que no son tu especialidad y que existe Flight Agent. "
            "Responde en el idioma del usuario."
        ),
    },
}
if ROLE not in CONFIG:
    raise ValueError(f"AGENT_ROLE no válido: {ROLE}")

llm = ChatOllama(model=MODEL, base_url=BASE_URL, temperature=0, num_ctx=4096,
                 reasoning=False, client_kwargs={"timeout": 180.0})
agent = create_agent(model=llm, tools=CONFIG[ROLE]["tools"], system_prompt=CONFIG[ROLE]["prompt"],
                     middleware=[trace_model, trace_tool])
app = FastAPI(title=f"{ROLE.title()} Agent", version="5.0.0")
configure_telemetry(app, ROLE)


class ChatRequest(BaseModel):
    mensaje: str = Field(min_length=1, max_length=4000)


@app.get("/")
def inicio():
    return {"agente": ROLE, "modelo": MODEL, "pod": socket.gethostname(),
            "herramientas_disponibles": [t.name for t in CONFIG[ROLE]["tools"]]}


@app.get("/health")
def health():
    # Salud de la API, no del LLM externo.
    return {"status": "ok", "agente": ROLE, "pod": socket.gethostname()}


@app.post("/chat")
def chat(request: ChatRequest):
    started = perf_counter()
    log_event(logging.INFO, "request_started", "Nueva petición", model=MODEL)
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": request.mensaje}]},
                              config={"recursion_limit": 12})
    except Exception as exc:
        log_event(logging.ERROR, "request_failed", f"Fallo durante la ejecución de {ROLE}",
                  exc_info=True, duration_ms=round((perf_counter() - started) * 1000, 2))
        raise HTTPException(status_code=502, detail="El agente no pudo completar la petición. Consulta kubectl logs.") from exc
    messages = result["messages"]
    tools = [m.name for m in messages if isinstance(m, ToolMessage)]
    log_event(logging.INFO, "request_completed", f"Petición de {ROLE} completada",
              tools=tools, duration_ms=round((perf_counter() - started) * 1000, 2))
    return {"trace_id": current_trace_id(), "agente": ROLE, "respuesta": messages[-1].content, "modelo": MODEL,
            "herramientas": tools, "pod": socket.gethostname(),
            "datos_meteorologicos_simulados": ROLE == "weather"}
