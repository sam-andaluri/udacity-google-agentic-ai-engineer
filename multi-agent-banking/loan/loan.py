"""Loan assessment: typed extraction, parallel evidence, exact math, A2A, decision.

Only the fixed final message leaves the workflow as content. Internal state
remains available to the developer in ADK Web, not in customer A2A artifacts.
"""
import asyncio
import json
import logging
import os
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from pathlib import Path
from typing import Callable
from uuid import uuid4

import httpx
from google.adk.agents import BaseAgent, LlmAgent, ParallelAgent, SequentialAgent
from google.adk.events import Event, EventActions
from google.genai.types import Content, Part
from pydantic import Field

from .db_tools import get_outstanding_balance
from .documents import load_customer_profile_pdf, load_policy_pdf
from .schemas import (CustomerProfile, EquityCheck, EquityRequirement, LoanDecision,
                      LoanRequest, OutstandingBalance, PolicyCriteria)

logger = logging.getLogger(__name__)
from .model import create_model, generation_config, model_planner
RATINGS = {name: i for i, name in enumerate(("Poor", "Fair", "Good", "Great", "Excellent"))}
UNAVAILABLE = "I’m sorry, I cannot assess your loan request right now. Please contact a loan officer."
APPROVED = "Your prototype loan request is approved. A loan officer will contact you shortly. This assessment does not create a loan."
DECLINED = "I’m sorry, we cannot approve your loan request at this time. Please contact a loan officer to discuss your options."
STATE_KEYS = ("requested_loan", "outstanding_balance", "policy_criteria", "customer_profile",
              "equity_requirement", "equity_check", "loan_decision")
MODEL_BUDGET_KEY = "temp:loan_model_calls"


def limit_model_calls(callback_context, llm_request):
    """Fail closed if a workflow stage does not finish within six model calls."""
    counts = dict(callback_context.state.get(MODEL_BUDGET_KEY) or {})
    name = callback_context.agent_name
    if counts.get(name, 0) >= 6:
        raise RuntimeError("Loan stage model-call limit exceeded.")
    counts[name] = counts.get(name, 0) + 1
    callback_context.state[MODEL_BUDGET_KEY] = counts


def load_instructions(name):
    return Path(__file__).with_name(name).read_text()


def money(value):
    """Validate USD amounts without accepting NaN, infinity, or fractions of cents."""
    value = Decimal(str(value))
    if not value.is_finite() or value < 0 or value != value.quantize(Decimal("0.01")):
        raise ValueError("Invalid USD amount.")
    return value


def required_equity(outstanding, requested, ratio):
    """Floor to cents: a cent-valued balance exceeds x exactly when it exceeds floor(x)."""
    debt = money(outstanding) + money(requested)
    ratio = Decimal(str(ratio))
    if not ratio.is_finite() or ratio <= 0:
        raise ValueError("Invalid debt-to-equity ratio.")
    return (debt / ratio).quantize(Decimal("0.01"), rounding=ROUND_FLOOR)


def state_event(agent, ctx, key, value, message=None):
    """Store JSON-safe state. Only explicit customer messages have content."""
    return Event(author=agent.name, invocation_id=ctx.invocation_id,
                 actions=EventActions(state_delta={key: value}),
                 content=Content(role="model", parts=[Part(text=message)]) if message else None)


class OutstandingBalanceAgent(BaseAgent):
    """Read debt exactly once, without an open-ended model/tool loop."""
    output_key: str = "outstanding_balance"
    output_schema: type = OutstandingBalance
    balance_reader: Callable = Field(default=get_outstanding_balance, exclude=True, repr=False)

    async def _run_async_impl(self, ctx):
        rows = await asyncio.to_thread(self.balance_reader)
        if isinstance(rows, str):
            rows = json.loads(rows)
        if (not isinstance(rows, list) or len(rows) != 1
                or not isinstance(rows[0], dict) or set(rows[0]) != {"outstanding_balance"}):
            raise ValueError("Invalid outstanding balance result.")
        result = self.output_schema(outstanding_balance=str(money(rows[0]["outstanding_balance"])))
        yield state_event(self, ctx, self.output_key, result.model_dump())


class TotalValueAgent(BaseAgent):
    """Custom arithmetic agent. No LLM calculates monetary values."""
    output_key: str = "equity_requirement"
    output_schema: type = EquityRequirement

    async def _run_async_impl(self, ctx):
        request = LoanRequest.model_validate(ctx.session.state["requested_loan"])
        policy = PolicyCriteria.model_validate(ctx.session.state["policy_criteria"])
        debt = OutstandingBalance.model_validate(ctx.session.state["outstanding_balance"])
        if not policy.supported:
            return
        amount = required_equity(debt.outstanding_balance, request.amount, policy.debt_to_equity_ratio)
        result = self.output_schema(required_deposits=str(amount))
        yield state_event(self, ctx, self.output_key, result.model_dump())


async def deposit_equity_check(target: str, url: str) -> bool:
    """A fresh A2A context sends only one threshold, never loan/profile state."""
    request = {"operation": "check-minimum-balance", "target": float(money(target))}
    message_id = uuid4().hex
    payload = {"jsonrpc": "2.0", "id": message_id, "method": "message/send", "params": {
        "message": {"role": "user", "messageId": message_id,
                    "parts": [{"kind": "text", "text": json.dumps(request)}]}}}
    async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
    data = response.json()
    if data.get("error"):
        raise ValueError("Deposit agent returned an A2A error.")
    result = data["result"]
    if result.get("status", {}).get("state") != "completed":
        raise ValueError("Deposit task did not complete.")
    text = "".join(part.get("text", "") for artifact in result.get("artifacts", [])
                   for part in artifact.get("parts", []))
    value = json.loads(text)
    if set(value) != {"meets_minimum"} or type(value["meets_minimum"]) is not bool:
        raise ValueError("Deposit agent did not return an exact boolean contract.")
    return value["meets_minimum"]


class CheckEquityAgent(BaseAgent):
    output_key: str = "equity_check"
    output_schema: type = EquityCheck

    async def _run_async_impl(self, ctx):
        policy = PolicyCriteria.model_validate(ctx.session.state["policy_criteria"])
        if not policy.supported:
            return
        target = EquityRequirement.model_validate(ctx.session.state["equity_requirement"]).required_deposits
        meets = await deposit_equity_check(target, os.getenv("DEPOSIT_AGENT_URL", "http://localhost:8000/a2a/deposit"))
        yield state_event(self, ctx, self.output_key, self.output_schema(meets_minimum=meets).model_dump())


def decide(policy, profile, equity):
    """Require both equity and the policy rating. Missing criteria fail closed."""
    policy = PolicyCriteria.model_validate(policy)
    profile = CustomerProfile.model_validate(profile)
    if not policy.supported:
        return LoanDecision(status="declined", message=DECLINED)
    equity = EquityCheck.model_validate(equity)
    if policy.minimum_rating not in RATINGS:
        raise ValueError("Missing rating criterion.")
    approved = equity.meets_minimum and RATINGS[profile.rating] >= RATINGS[policy.minimum_rating]
    return LoanDecision(status="approved" if approved else "declined", message=APPROVED if approved else DECLINED)


class DecisionAgent(BaseAgent):
    output_key: str = "loan_decision"
    output_schema: type = LoanDecision

    async def _run_async_impl(self, ctx):
        decision = decide(ctx.session.state["policy_criteria"], ctx.session.state["customer_profile"],
                          ctx.session.state.get("equity_check"))
        yield state_event(self, ctx, self.output_key, decision.model_dump(), decision.message)


class LoanApprovalAgent(SequentialAgent):
    """Sequential orchestration with clarification, state reset, and safe output.

    Intermediate content is removed before events reach ADK/A2A consumers.
    Typed state deltas remain available in the local developer trace.
    """
    async def _run_async_impl(self, ctx):
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    actions=EventActions(state_delta={key: None for key in STATE_KEYS}))
        # Keep raw function-call events in a private history. Removing them from
        # the history used by the model would break tool-call/result pairing.
        private_ctx = ctx.model_copy(update={"session": ctx.session.model_copy(deep=True)})
        private_ctx.session.state.update({key: None for key in STATE_KEYS})
        private_ctx.session.state[MODEL_BUDGET_KEY] = {}
        try:
            for index, child in enumerate(self.sub_agents):
                async for event in child.run_async(private_ctx):
                    private_ctx.session.events.append(event)
                    private_ctx.session.state.update(event.actions.state_delta)
                    if child.name != "decision_agent":
                        # Prevent structured policy/profile/tool content from becoming
                        # customer artifacts. State deltas still drive later stages.
                        event = event.model_copy(update={"content": None})
                    yield event
                if index == 0:
                    request = LoanRequest.model_validate(private_ctx.session.state["requested_loan"])
                    question = None
                    if request.amount is None:
                        question = "How much would you like to borrow?"
                    elif request.loan_type is None:
                        question = "What will you use the loan for?"
                    else:
                        if money(request.amount) <= 0:
                            question = "Please provide a loan amount greater than zero."
                    if question:
                        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                                    content=Content(role="model", parts=[Part(text=question)]))
                        return
        except Exception as exc:
            # Do not log private document contents, targets, or raw responses.
            logger.warning("Loan assessment stopped (%s)", type(exc).__name__)
            decision = LoanDecision(status="unavailable", message=UNAVAILABLE)
            yield state_event(self, ctx, "loan_decision", decision.model_dump(), decision.message)


def build_approval_agent():
    """Each instance owns its children. Parallel branches write separate keys."""
    def llm(name, prompt, schema, key, tools=None):
        return LlmAgent(name=name, model=create_model(), generate_content_config=generation_config(), planner=model_planner(), instruction=load_instructions(prompt),
                        tools=tools or [], output_schema=schema, output_key=key,
                        before_model_callback=limit_model_calls,
                        disallow_transfer_to_parent=True, disallow_transfer_to_peers=True)
    return LoanApprovalAgent(name="loan_approval_agent",
        description="Assess a new loan after collecting its amount and purpose.",
        sub_agents=[
            llm("get_requested_value_agent", "loan-request-prompt.txt", LoanRequest, "requested_loan"),
            ParallelAgent(name="gather_evidence_agent", sub_agents=[
                OutstandingBalanceAgent(name="outstanding_balance_agent"),
                llm("policy_agent", "policy-prompt.txt", PolicyCriteria, "policy_criteria", [load_policy_pdf]),
                llm("user_profile_agent", "user-profile-base-prompt.txt", CustomerProfile,
                    "customer_profile", [load_customer_profile_pdf, load_policy_pdf]),
            ]),
            TotalValueAgent(name="total_value_agent"),
            CheckEquityAgent(name="check_equity_agent"),
            DecisionAgent(name="decision_agent"),
        ])


loan_approval_agent = build_approval_agent()
