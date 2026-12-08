"""Independent loan specialist with no direct deposit database access."""
import os
from pathlib import Path
from google.adk.agents import Agent
from .model import create_model, generation_config, model_planner
from .db_tools import list_loans, get_loan_balance, get_loan_details, get_next_payment
from .general import ask_manager
from .loan import loan_approval_agent

root_agent = Agent(
    name="loan", model=create_model(), generate_content_config=generation_config(), planner=model_planner(),
    description="Read-only loan information and prototype new loan assessments.",
    instruction=Path(__file__).with_name("agent-prompt.txt").read_text(),
    tools=[list_loans, get_loan_balance, get_loan_details, get_next_payment, ask_manager],
    sub_agents=[loan_approval_agent],
)
