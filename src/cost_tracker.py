"""LLM cost tracking for Code Sentinel."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class CostRecord:
    """Record of LLM API cost."""
    model: str
    input_tokens: int
    output_tokens: int
    cost_cents: float  # cost in cents (1/100 yuan)


# Pricing table: yuan per million tokens
LLM_PRICING = {
    "qwen3.6-35b-a3b": {"input": 0.8, "output": 2.0},
    "MiniMax-Text-01": {"input": 1.0, "output": 3.0},
    "glm-4-flash": {"input": 0.0, "output": 0.0},
    "qwen-turbo": {"input": 0.3, "output": 0.6},
    "qwen-plus": {"input": 0.8, "output": 2.0},
    "qwen-max": {"input": 2.0, "output": 6.0},
}

# Default pricing for unknown models
DEFAULT_PRICING = {"input": 1.0, "output": 3.0}


def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> CostRecord:
    """Calculate cost for LLM API usage.

    Args:
        model: Model name.
        input_tokens: Number of input tokens.
        output_tokens: Number of output tokens.

    Returns:
        CostRecord with calculated cost.
    """
    pricing = LLM_PRICING.get(model, DEFAULT_PRICING)

    # Cost in yuan
    cost_yuan = (
        input_tokens * pricing["input"] + output_tokens * pricing["output"]
    ) / 1_000_000

    # Convert to cents
    cost_cents = cost_yuan * 100

    return CostRecord(
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_cents=round(cost_cents, 4),
    )


def extract_token_usage(response_json: dict) -> tuple[int, int]:
    """Extract token usage from LLM API response.

    Args:
        response_json: The raw JSON response from the LLM API.

    Returns:
        Tuple of (input_tokens, output_tokens).
    """
    usage = response_json.get("usage", {})
    input_tokens = usage.get("prompt_tokens", 0)
    output_tokens = usage.get("completion_tokens", 0)
    return input_tokens, output_tokens
