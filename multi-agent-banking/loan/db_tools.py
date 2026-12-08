"""Read-only loan tools. No deposit database access."""
from .db import tool


def list_loans() -> str:
    """List existing loan types."""
    return tool("list-loans")()


def get_loan_balance(loan_type: str) -> str:
    """Get the outstanding balance for a named loan."""
    return tool("get-loan-balance")(loan_type=loan_type)


def get_loan_details(loan_type: str) -> str:
    """Get origination, principal, term in months, and monthly payment."""
    return tool("get-loan-details")(loan_type=loan_type)


def get_next_payment(loan_type: str) -> str:
    """Get the next scheduled date in the historical sample data."""
    return tool("get-next-payment")(loan_type=loan_type)


def get_outstanding_balance() -> str:
    """Get total outstanding debt for internal loan assessment."""
    return tool("get-outstanding-balance")()
