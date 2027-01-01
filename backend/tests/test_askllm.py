"""Unit tests for AskLLM response formatting and normalization."""

import asyncio

import pandas as pd

from app.services.askllm import (
    _extract_content,
    _normalize_answer,
    answer_csv_question,
)


def test_normalize_answer_strips_think_and_outer_markdown_fence():
    raw = (
        "<think>internal reasoning</think>\n"
        "```markdown\n"
        "# Summary\r\n\r\n\r\n"
        "• First point   \r\n"
        "• Second point\n"
        "```"
    )
    assert _normalize_answer(raw) == "## Summary\n\n- First point\n- Second point"


def test_normalize_answer_cleans_latex_outside_code_only():
    raw = (
        "The formula is \\[ \\text{missing\\_percent} = \\frac{missing}{rows} \\times 100 \\].\n"
        "Inline math: $\\mu \\approx 4.2$ and price is $100.\n"
        "Keep code untouched: `$\\frac{a}{b}$`.\n"
        "```python\n"
        'x = r"\\frac{1}{2}"\n'
        "```"
    )
    result = _normalize_answer(raw)
    assert r"\[" not in result
    assert r"\frac{missing}{rows}" not in result
    assert "(missing) / (rows) × 100" in result
    assert "μ ≈ 4.2" in result
    assert "$100" in result
    assert "`$\\frac{a}{b}$`" in result
    assert 'x = r"\\frac{1}{2}"' in result


def test_extract_content_handles_string_and_parts_list():
    assert _extract_content({"message": {"content": "Hello"}}) == "Hello"
    assert (
        _extract_content(
            {
                "message": {
                    "content": [
                        {"type": "text", "text": "Part 1"},
                        {"type": "other", "text": "Ignored"},
                        {"type": "text", "text": "Part 2"},
                    ]
                }
            }
        )
        == "Part 1\nPart 2"
    )


def test_answer_csv_question_returns_normalized_markdown_payload(monkeypatch):
    captured: dict = {}

    class DummyResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": "# Key Finding\n\nMean is \\( \\mu = 20 \\)."
                        }
                    }
                ]
            }

    class DummyClient:
        def __init__(self, timeout):
            captured["timeout"] = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers, json):
            captured["url"] = url
            captured["payload"] = json
            return DummyResponse()

    monkeypatch.setattr("app.services.askllm.httpx.AsyncClient", DummyClient)

    frame = pd.DataFrame({"revenue": [10, 20, 30], "region": ["N", "S", "N"]})
    result = asyncio.run(
        answer_csv_question(
            frame=frame,
            question="What is the mean revenue?",
            history=[{"role": "user", "content": "   "}],
            api_key="test-key",
            model="openai/gpt-oss-120b",
        )
    )

    assert result["format"] == "markdown"
    assert result["answer"] == "## Key Finding\n\nMean is μ = 20."
    assert result["included_rows"] == 0
    assert result["total_rows"] == 3
    # Empty history entry was skipped
    assert len(captured["payload"]["messages"]) == 2
