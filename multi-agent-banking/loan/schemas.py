"""Typed state contracts for the loan approval workflow."""
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

Rating = Literal["Poor", "Fair", "Good", "Great", "Excellent"]
LoanType = Literal["auto", "recreational", "home_improvement", "personal", "unsupported"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoanRequest(StrictModel):
    loan_type: Optional[LoanType] = None
    amount: Optional[str] = Field(default=None, description="USD amount as a decimal string, or null if missing.")


class OutstandingBalance(StrictModel):
    outstanding_balance: str


class PolicyCriteria(StrictModel):
    supported: bool
    debt_to_equity_ratio: Optional[str] = None
    minimum_rating: Optional[Rating] = None
    source: str
    generation: str


class CustomerProfile(StrictModel):
    rating: Rating
    source: str
    generation: str


class EquityRequirement(StrictModel):
    required_deposits: str


class EquityCheck(StrictModel):
    meets_minimum: bool


class LoanDecision(StrictModel):
    status: Literal["approved", "declined", "unavailable"]
    message: str
