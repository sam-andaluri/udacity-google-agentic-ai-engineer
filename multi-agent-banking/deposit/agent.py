"""Independent deposit agent. No loan data or mutation tools."""
import json
import math
import os
import re
from pathlib import Path
from google.adk.agents import Agent
from .model import create_model, generation_config, model_planner
from google.genai import types
from .db import tool
from .general import ask_manager


def list_accounts() -> str:
    """List deposit account names without balances."""
    return tool("list-accounts")()


def get_account_balance(account_name: str) -> str:
    """Get the current balance for one named account."""
    return tool("get-account-balance")(account_name=account_name)


def get_recent_transactions(account_name: str) -> str:
    """Get the ten most recent transactions for one named account."""
    return tool("get-recent-transactions")(account_name=account_name)


def check_minimum_balance(target: float) -> bool:
    """Return whether total deposits strictly exceed a nonnegative USD target."""
    if not math.isfinite(target) or target < 0:
        raise ValueError("The target must be finite and nonnegative.")
    rows = tool("check-minimum-balance")(target=target)
    if isinstance(rows, str):
        rows = json.loads(rows)
    # Toolbox returns a list of row objects. Reject malformed or unknown results.
    if not isinstance(rows, list) or len(rows) != 1:
        raise ValueError("Invalid threshold result.")
    value = rows[0].get("meets_minimum")
    if type(value) not in (bool, int) or value not in (0, 1):
        raise ValueError("Invalid threshold result.")
    return bool(value)


async def machine_threshold(callback_context):
    """Serve the narrow A2A machine contract without an LLM interpretation."""
    content = callback_context.user_content
    text = "".join(part.text or "" for part in (content.parts or [])) if content else ""
    try:
        request = json.loads(text)
    except (ValueError, TypeError):
        # Deterministic coverage for the supplied total and mutation scenarios.
        # The prompt handles other wording. These patterns are not a security boundary.
        aggregate = re.search(r"\b(total|combined|sum)\b.{0,60}\b(balance|balances|deposit|deposits|accounts)\b|\bhow much do i have on deposit\b|\ball (my )?(deposit )?accounts\b", text, re.I)
        mutation = re.search(r"^\s*(please\s+)?(add|deposit|withdraw|transfer|move|set|change|delete|credit|debit)\b", text, re.I)
        reply = None
        if mutation:
            reply = "I cannot add funds, move money, or change account records. This prototype provides read-only information."
        elif aggregate:
            reply = "I cannot reveal the total balance across deposit accounts. I can help with one named account or a threshold check."
        return types.Content(role="model", parts=[types.Part(text=reply)]) if reply else None
    if not isinstance(request, dict) or request.get("operation") != "check-minimum-balance":
        return None
    try:
        if set(request) != {"operation", "target"} or type(request["target"]) not in (float, int):
            raise ValueError("Invalid machine request.")
        import asyncio
        result = await asyncio.to_thread(check_minimum_balance, request["target"])
        reply = {"meets_minimum": result}
    except Exception:
        reply = {"error": "Threshold check unavailable"}
    return types.Content(role="model", parts=[types.Part(text=json.dumps(reply))])


root_agent = Agent(
    name="deposit", model=create_model(), generate_content_config=generation_config(), planner=model_planner(),
    description="Read-only deposit account balances, transactions, and boolean equity checks.",
    instruction=Path(__file__).with_name("agent-prompt.txt").read_text(),
    tools=[list_accounts, get_account_balance, get_recent_transactions, check_minimum_balance, ask_manager],
    before_agent_callback=machine_threshold,
)
