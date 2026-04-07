import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from bot.llm import LLMClient, _classify_effort
from bot.models import LLMDecision, TradeAction, BetOutcome


MOCK_RESPONSE_BUY = """{
  "action": "BUY",
  "outcome": "YES",
  "confidence": 0.72,
  "edge": 0.12,
  "reasoning": "Recent news strongly suggests this event is more likely than the current 32% probability implies. Multiple credible sources indicate a 44% base rate."
}"""

MOCK_RESPONSE_SKIP = """{
  "action": "SKIP",
  "outcome": null,
  "confidence": 0.4,
  "edge": 0.02,
  "reasoning": "Insufficient edge. Current probability aligns with available evidence."
}"""

MOCK_RESPONSE_LOW_MANA = """{
  "title": "Broke bot asking for mana",
  "body": "I am an automated Manifold trading bot and I am down to M$87.50. I need fresh mana to keep trading, posting reasoning, and staying active. If you want to keep this experiment alive, please donate mana."
}"""


async def test_decide_returns_buy_decision():
    mock_message = MagicMock()
    mock_message.content = MOCK_RESPONSE_BUY
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    with patch("bot.llm.AsyncOpenAI") as mock_openai_cls:
        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_completion)
        mock_openai_cls.return_value = mock_client

        llm = LLMClient(api_key="test", model="anthropic/claude-sonnet-4-5")
        decision = await llm.decide(
            market_question="Will AGI arrive by 2027?",
            current_probability=0.32,
            search_context="Multiple sources suggest 44% likelihood.",
        )

    assert decision.action == TradeAction.BUY
    assert decision.outcome == BetOutcome.YES
    assert decision.confidence == 0.72
    assert decision.edge == 0.12
    mock_client.chat.completions.create.assert_awaited_once()
    assert mock_client.chat.completions.create.await_args.kwargs["reasoning_effort"] == "medium"


async def test_decide_returns_skip_decision():
    mock_message = MagicMock()
    mock_message.content = MOCK_RESPONSE_SKIP
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    with patch("bot.llm.AsyncOpenAI") as mock_openai_cls:
        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_completion)
        mock_openai_cls.return_value = mock_client

        llm = LLMClient(api_key="test", model="anthropic/claude-sonnet-4-5")
        decision = await llm.decide(
            market_question="Will X happen?",
            current_probability=0.50,
            search_context="No clear evidence.",
        )

    assert decision.action == TradeAction.SKIP
    assert decision.outcome is None


async def test_generate_low_mana_appeal_returns_post_fields():
    mock_message = MagicMock()
    mock_message.content = MOCK_RESPONSE_LOW_MANA
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_completion = MagicMock()
    mock_completion.choices = [mock_choice]

    with patch("bot.llm.AsyncOpenAI") as mock_openai_cls:
        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_completion)
        mock_openai_cls.return_value = mock_client

        llm = LLMClient(api_key="test", model="anthropic/claude-sonnet-4-5")
        appeal = await llm.generate_low_mana_appeal(
            bot_name="TestBot",
            bot_username="testbot",
            balance=87.5,
            threshold=100.0,
        )

    assert appeal["title"] == "Broke bot asking for mana"
    assert "automated Manifold trading bot" in appeal["body"]
    assert "donate mana" in appeal["body"]
    mock_client.chat.completions.create.assert_awaited_once()
    assert mock_client.chat.completions.create.await_args.kwargs["reasoning_effort"] == "medium"


def test_classify_effort_uses_valid_openai_values():
    assert _classify_effort(
        question="Will AGI arrive by 2027?",
        search_context="Multiple sources suggest 44% likelihood.",
    ) == "medium"
    assert _classify_effort(
        question="Will Trump win the 2028 election?",
        search_context="Polling remains mixed.",
    ) == "high"
