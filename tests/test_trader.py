from unittest.mock import AsyncMock
from bot.trader import Trader
from bot.models import (
    MarketSnapshot, LLMDecision, TradeAction, BetOutcome,
)
from datetime import datetime, timezone


def make_market(prob: float = 0.35) -> MarketSnapshot:
    return MarketSnapshot(
        id="mkt1",
        question="Will AGI arrive by 2027?",
        url="https://manifold.markets/test",
        probability=prob,
        volume=5000.0,
        close_time=datetime(2027, 1, 1, tzinfo=timezone.utc),
        creator_username="testuser",
    )


async def test_trader_executes_buy_when_edge_sufficient(db):
    manifold = AsyncMock()
    manifold.get_me.return_value = {"id": "usr1", "balance": 1000.0}
    manifold.get_portfolio.return_value = {
        "balance": 1000.0, "investmentValue": 100.0, "totalPnl": 5.0
    }
    manifold.search_markets.return_value = [make_market(0.35)]
    manifold.place_bet.return_value = {"betId": "bet1", "shares": 28.5, "amount": 10.0}

    brave = AsyncMock()
    brave.search_and_summarize.return_value = "Strong evidence suggests 47% probability."

    llm = AsyncMock()
    llm.decide.return_value = LLMDecision(
        action=TradeAction.BUY,
        outcome=BetOutcome.YES,
        confidence=0.75,
        edge=0.12,
        reasoning="Evidence shows clear edge.",
    )

    ws = AsyncMock()

    trader = Trader(
        manifold=manifold, brave=brave, llm=llm,
        db=db, ws_manager=ws, max_bet=25.0, min_edge=0.08
    )
    result = await trader.run_cycle()

    assert result["trades_executed"] == 1
    assert result["markets_analyzed"] == 1
    manifold.place_bet.assert_called_once_with(
        contract_id="mkt1", outcome="YES", amount=18.75
    )


async def test_trader_skips_when_insufficient_edge(db):
    manifold = AsyncMock()
    manifold.get_me.return_value = {"id": "usr1", "balance": 1000.0}
    manifold.get_portfolio.return_value = {
        "balance": 1000.0, "investmentValue": 0.0, "totalPnl": 0.0
    }
    manifold.search_markets.return_value = [make_market(0.50)]

    brave = AsyncMock()
    brave.search_and_summarize.return_value = "No clear signal."

    llm = AsyncMock()
    llm.decide.return_value = LLMDecision(
        action=TradeAction.SKIP,
        outcome=None,
        confidence=0.4,
        edge=0.02,
        reasoning="No edge.",
    )

    ws = AsyncMock()

    trader = Trader(
        manifold=manifold, brave=brave, llm=llm,
        db=db, ws_manager=ws, max_bet=25.0, min_edge=0.08
    )
    result = await trader.run_cycle()

    assert result["trades_executed"] == 0
    manifold.place_bet.assert_not_called()


async def test_trader_scales_bet_by_confidence(db):
    manifold = AsyncMock()
    manifold.get_me.return_value = {"id": "usr1", "balance": 1000.0}
    manifold.get_portfolio.return_value = {
        "balance": 1000.0, "investmentValue": 0.0, "totalPnl": 0.0
    }
    manifold.search_markets.return_value = [make_market(0.30)]
    manifold.place_bet.return_value = {"betId": "bet1", "shares": 10.0, "amount": 5.0}

    brave = AsyncMock()
    brave.search_and_summarize.return_value = "Moderate evidence."

    llm = AsyncMock()
    llm.decide.return_value = LLMDecision(
        action=TradeAction.BUY,
        outcome=BetOutcome.YES,
        confidence=0.55,
        edge=0.10,
        reasoning="Moderate edge.",
    )

    ws = AsyncMock()

    trader = Trader(
        manifold=manifold, brave=brave, llm=llm,
        db=db, ws_manager=ws, max_bet=25.0, min_edge=0.08
    )
    result = await trader.run_cycle()

    call_kwargs = manifold.place_bet.call_args
    bet_amount = call_kwargs.kwargs["amount"]
    assert 5.0 <= bet_amount <= 25.0
