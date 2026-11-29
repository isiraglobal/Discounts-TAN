"""
Discounts-TAN Automation Pipeline package.
"""

from python.pipeline.planner import Deal, Step, PlanResult, plan_roll
from python.pipeline.deal_puller import DealPuller, parse_markdown_snapshot, validate_deal_schema
from python.pipeline.instructions import format_instructions_markdown, format_instructions_html
from python.pipeline.emailer import Emailer, EmailDeliveryResult

__all__ = [
    "Deal",
    "Step",
    "PlanResult",
    "plan_roll",
    "DealPuller",
    "parse_markdown_snapshot",
    "validate_deal_schema",
    "format_instructions_markdown",
    "format_instructions_html",
    "Emailer",
    "EmailDeliveryResult",
]
