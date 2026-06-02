"""Tests for cost tracking."""

import pytest

from src.cost_tracker import calculate_cost, extract_token_usage, CostRecord


class TestCalculateCost:
    """Test the calculate_cost function."""

    def test_qwen_model(self):
        """Calculates cost for qwen3.6-35b-a3b model."""
        result = calculate_cost("qwen3.6-35b-a3b", 1000, 500)
        # (1000 * 0.8 + 500 * 2.0) / 1_000_000 * 100 = 0.18 cents
        assert result.model == "qwen3.6-35b-a3b"
        assert result.input_tokens == 1000
        assert result.output_tokens == 500
        assert abs(result.cost_cents - 0.18) < 0.01

    def test_minimax_model(self):
        """Calculates cost for MiniMax model."""
        result = calculate_cost("MiniMax-Text-01", 2000, 1000)
        # (2000 * 1.0 + 1000 * 3.0) / 1_000_000 * 100 = 0.5 cents
        assert abs(result.cost_cents - 0.5) < 0.01

    def test_free_model(self):
        """Calculates cost for free model (glm-4-flash)."""
        result = calculate_cost("glm-4-flash", 5000, 2000)
        assert result.cost_cents == 0.0

    def test_unknown_model(self):
        """Uses default pricing for unknown models."""
        result = calculate_cost("unknown-model", 1000, 500)
        # (1000 * 1.0 + 500 * 3.0) / 1_000_000 * 100 = 0.25 cents
        assert abs(result.cost_cents - 0.25) < 0.01

    def test_zero_tokens(self):
        """Handles zero tokens."""
        result = calculate_cost("qwen3.6-35b-a3b", 0, 0)
        assert result.cost_cents == 0.0

    def test_large_tokens(self):
        """Handles large token counts."""
        result = calculate_cost("qwen3.6-35b-a3b", 1_000_000, 500_000)
        # (1_000_000 * 0.8 + 500_000 * 2.0) / 1_000_000 * 100 = 180.0 cents
        assert abs(result.cost_cents - 180.0) < 0.01


class TestExtractTokenUsage:
    """Test the extract_token_usage function."""

    def test_standard_response(self):
        """Extracts tokens from standard API response."""
        response = {
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
            }
        }
        input_tokens, output_tokens = extract_token_usage(response)
        assert input_tokens == 100
        assert output_tokens == 50

    def test_missing_usage(self):
        """Handles missing usage field."""
        response = {"choices": []}
        input_tokens, output_tokens = extract_token_usage(response)
        assert input_tokens == 0
        assert output_tokens == 0

    def test_partial_usage(self):
        """Handles partial usage data."""
        response = {"usage": {"prompt_tokens": 100}}
        input_tokens, output_tokens = extract_token_usage(response)
        assert input_tokens == 100
        assert output_tokens == 0

    def test_empty_response(self):
        """Handles empty response."""
        response = {}
        input_tokens, output_tokens = extract_token_usage(response)
        assert input_tokens == 0
        assert output_tokens == 0
