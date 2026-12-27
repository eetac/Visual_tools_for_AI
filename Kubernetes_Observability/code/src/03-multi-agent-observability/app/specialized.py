"""Shared API for two specialist agents. AGENT_ROLE selects the agent."""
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
    """Calculate flight time in minutes from distance in NM and ground speed in knots."""
    if distance_nm < 0 or speed_kt <= 0:
        return {"error": "Distance must be nonnegative and speed must be positive."}
    minutes = round(distance_nm / speed_kt * 60, 2)
    log_event(logging.INFO, "flight_time_calculated", "Flight time calculated",
              tool="calculate_flight_time", distance_nm=distance_nm, speed_kt=speed_kt,
              flight_time_minutes=minutes)
    return {"flight_time_minutes": minutes}


# These fictional data are for the exercise only and do not reflect current weather.
WEATHER = {
    "LEBL": {"airport": "Barcelona", "temperature_c": 21, "wind_kt": 12, "conditions": "Clear"},
    "LEMD": {"airport": "Madrid", "temperature_c": 18, "wind_kt": 8, "conditions": "Partly cloudy"},
    "LFPG": {"airport": "Paris Charles de Gaulle", "temperature_c": 12, "wind_kt": 15, "conditions": "Rain"},
}


@tool
def get_weather(icao: str) -> dict:
    """Look up SIMULATED weather by airport ICAO code (LEBL, LEMD or LFPG)."""
    icao = icao.strip().upper()
    log_event(logging.INFO, "simulated_weather_lookup", "Simulated weather lookup",
              tool="get_weather", icao=icao, simulated=True)
    if icao not in WEATHER:
        return {"simulated": True, "error": f"No test data for {icao}", "available_icao": list(WEATHER)}
    return {"simulated": True, "icao": icao, **WEATHER[icao]}


CONFIG = {
    "flight": {
        "tools": [calculate_flight_time],
        "prompt": (
            "You are Flight Agent, an educational specialist in flight times. "
            "Use calculate_flight_time whenever a calculation is requested and you have "
            "the distance in NM and ground speed in knots. Ask for any missing data. "
            "Do not invent data or present the results as operational flight planning. "
            "For weather requests, explain that Weather Agent handles this specialty. "
            "Respond in the user's language."
        ),
    },
    "weather": {
        "tools": [get_weather],
        "prompt": (
            "You are Weather Agent, a specialist in SIMULATED airport weather. "
            "Use get_weather for weather requests. Identify the ICAO code or ask for it if ambiguous. "
            "Always state that the data are fictional, do not reflect actual weather and are unsuitable for operational use. "
            "If the tool has no data, do not invent any. "
            "For flight calculations, explain that Flight Agent handles this specialty. "
            "Respond in the user's language."
        ),
    },
}
if ROLE not in CONFIG:
    raise ValueError(f"Invalid AGENT_ROLE: {ROLE}")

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
    # Check API health independently of the external LLM.
    return {"status": "ok", "agente": ROLE, "pod": socket.gethostname()}


@app.post("/chat")
def chat(request: ChatRequest):
    started = perf_counter()
    log_event(logging.INFO, "request_started", "New request", model=MODEL)
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": request.mensaje}]},
                              config={"recursion_limit": 12})
    except Exception as exc:
        log_event(logging.ERROR, "request_failed", f"Execution failed for {ROLE}",
                  exc_info=True, duration_ms=round((perf_counter() - started) * 1000, 2))
        raise HTTPException(status_code=502, detail="The agent could not complete the request. Check kubectl logs.") from exc
    messages = result["messages"]
    tools = [m.name for m in messages if isinstance(m, ToolMessage)]
    log_event(logging.INFO, "request_completed", f"Request handled by {ROLE} completed",
              tools=tools, duration_ms=round((perf_counter() - started) * 1000, 2))
    return {"trace_id": current_trace_id(), "agente": ROLE, "respuesta": messages[-1].content, "modelo": MODEL,
            "herramientas": tools, "pod": socket.gethostname(),
            "datos_meteorologicos_simulados": ROLE == "weather"}
