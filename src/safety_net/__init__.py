"""Safety-net patterns for AI agents that read from and write to a CRM."""

from .citations import ValidationResult, validate_note
from .cohort import CohortRate, Deal, close_rate_at_maturity, naive_close_rate
from .crm import CRM, InMemoryCRM
from .heartbeat import Expectation, Run, RunStatus, SlotReport, SlotState, alerts, check
from .write_gate import GateError, Plan, PlannedWrite, VerificationError, WriteGate

__all__ = [
    "CRM",
    "CohortRate",
    "Deal",
    "Expectation",
    "GateError",
    "InMemoryCRM",
    "Plan",
    "PlannedWrite",
    "Run",
    "RunStatus",
    "SlotReport",
    "SlotState",
    "ValidationResult",
    "VerificationError",
    "WriteGate",
    "alerts",
    "check",
    "close_rate_at_maturity",
    "naive_close_rate",
    "validate_note",
]

__version__ = "0.1.0"
