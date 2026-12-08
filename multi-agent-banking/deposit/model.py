"""Department-local Gemini configuration for temporary quota errors."""
import os

from google.adk.models.google_llm import Gemini
from google.adk.planners import BuiltInPlanner
from google.genai.types import GenerateContentConfig, HttpRetryOptions, ThinkingConfig


def create_model():
    """Retry temporary quota/service errors within each model operation."""
    return Gemini(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        retry_options=HttpRetryOptions(
            attempts=5, initial_delay=65, max_delay=90, exp_base=1.3,
            jitter=0.2, http_status_codes=[429, 503],
        ),
    )


def generation_config():
    """Bound response length without changing ADK planner configuration."""
    return GenerateContentConfig(max_output_tokens=4096)


def model_planner():
    """Configure thinking through the planner interface required by ADK."""
    level = os.getenv("GEMINI_THINKING_LEVEL")
    return BuiltInPlanner(thinking_config=ThinkingConfig(thinking_level=level, include_thoughts=False)) if level else None
