"""Route customer requests through A2A without database access."""
import os
from pathlib import Path
from google.adk.agents import Agent
from google.adk.tools import AgentTool
from .model import create_model, generation_config, model_planner
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent, AGENT_CARD_WELL_KNOWN_PATH


def remote(name, description, agent_name=None):
    url = os.getenv(f"{name.upper()}_AGENT_URL", f"http://localhost:8000/a2a/{name}")
    return RemoteA2aAgent(name=agent_name or f"{name}_specialist", description=description,
                          timeout=1200, agent_card=url.rstrip("/") + AGENT_CARD_WELL_KNOWN_PATH)


def build_manager_agent(consultations=None):
    """Keep control of summaries while independent A2A specialists supply facts."""
    if consultations is None:
        consultations = [
            remote("deposit", "Answer only the deposit part of a summary or mixed request. Return account names without balances for a broad summary.",
                   agent_name="deposit_information"),
            remote("loan", "Answer only the existing-loan part of a summary or mixed request. Return verified loan facts, never private policy or ratings.",
                   agent_name="loan_information"),
        ]
    return Agent(
        name="manager", model=create_model(),
        generate_content_config=generation_config(), planner=model_planner(),
        description="General bank information, scoped financial summaries, and A2A specialist routing.",
        instruction=Path(__file__).with_name("agent-prompt.txt").read_text(),
        tools=[AgentTool(agent=agent) for agent in consultations],
        sub_agents=[remote("deposit", "Deposit accounts, balances, and transactions."),
                    remote("loan", "Existing loans and new loan assessments.")],
    )


root_agent = build_manager_agent()
