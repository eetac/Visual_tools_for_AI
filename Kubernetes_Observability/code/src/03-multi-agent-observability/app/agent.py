"""Example agent. LangChain creates and runs a LangGraph graph."""
import os
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_ollama import ChatOllama

MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")
BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434")


@tool
def calculate_flight_time(distance_nm: float, speed_kt: float) -> dict:
    """Calculate theoretical flight time in minutes from distance in NM and ground speed in knots."""
    if distance_nm < 0 or speed_kt <= 0:
        return {"error": "Distance must be nonnegative and speed must be positive."}
    minutes = distance_nm / speed_kt * 60
    print(f"[TOOL EXECUTED] calculate_flight_time: {distance_nm} NM, {speed_kt} kt -> {minutes:.2f} min", flush=True)
    return {"flight_time_minutes": round(minutes, 2)}


llm = ChatOllama(model=MODEL, base_url=BASE_URL, temperature=0, num_ctx=4096, reasoning=False, client_kwargs={"timeout": 180.0})
agent = create_agent(
    model=llm,
    tools=[calculate_flight_time],
    system_prompt=(
        "You are an aviation tutor. Respond in the user's language. "
        "For flight time calculations, always use calculate_flight_time if "
        "you have the distance in nautical miles and the ground speed in knots. "
        "Ask for missing data. Do not invent data. Answer other questions directly. "
        "Do not present these calculations as actual operational flight planning."
    ),
)
