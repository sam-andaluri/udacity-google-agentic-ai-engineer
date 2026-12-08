"""A2A manager consultation. Send only a general banking question."""
import os
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent, AGENT_CARD_WELL_KNOWN_PATH
from google.adk.tools import AgentTool

ask_manager = AgentTool(agent=RemoteA2aAgent(
    name="ask_manager", timeout=1200,
    description="Answer a general bank question only. Do not send account data or ask for specialist routing.",
    agent_card=os.getenv("MANAGER_AGENT_URL", "http://localhost:8000/a2a/manager").rstrip("/") + AGENT_CARD_WELL_KNOWN_PATH,
))
