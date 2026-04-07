from unittest.mock import AsyncMock
from bot.trader import Trader
from bot.models import (
    BotEvent, MarketSnapshot, LLMDecision, TradeAction, BetOutcome,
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
    manifold.get_positions.return_value = []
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
        db=db, ws_manager=ws, max_bet=25.0, max_turn_bet=100.0, min_edge=0.08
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
    manifold.get_positions.return_value = []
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
        db=db, ws_manager=ws, max_bet=25.0, max_turn_bet=100.0, min_edge=0.08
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
    manifold.get_positions.return_value = []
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
        db=db, ws_manager=ws, max_bet=25.0, max_turn_bet=100.0, min_edge=0.08
    )
    result = await trader.run_cycle()

    call_kwargs = manifold.place_bet.call_args
    bet_amount = call_kwargs.kwargs["amount"]
    assert 5.0 <= bet_amount <= 25.0


async def test_trader_posts_low_mana_appeal_once_when_balance_drops(db):
    manifold = AsyncMock()
    manifold.get_me.return_value = {"id": "usr1", "balance": 90.0, "name": "TestBot", "username": "testbot"}
    manifold.get_portfolio.return_value = {
        "balance": 90.0, "investmentValue": 0.0, "totalPnl": -10.0
    }
    manifold.get_positions.return_value = []
    manifold.search_markets.return_value = []
    manifold.create_post.return_value = {"post": {"id": "post123"}}

    brave = AsyncMock()
    llm = AsyncMock()
    llm.generate_low_mana_appeal.return_value = {
        "title": "Need mana",
        "body": "Please donate mana.\n\nI am nearly broke.",
    }
    ws = AsyncMock()

    trader = Trader(
        manifold=manifold,
        brave=brave,
        llm=llm,
        db=db,
        ws_manager=ws,
        low_mana_threshold=100.0,
        low_mana_beg_cooldown_minutes=720,
    )

    await trader.run_cycle()

    llm.generate_low_mana_appeal.assert_called_once()
    manifold.create_post.assert_called_once()
    call_kwargs = manifold.create_post.call_args.kwargs
    assert call_kwargs["title"] == "Need mana"
    assert call_kwargs["content"]["type"] == "doc"
    assert len(call_kwargs["content"]["content"]) == 2


async def test_trader_respects_low_mana_appeal_cooldown(db):
    manifold = AsyncMock()
    manifold.get_me.return_value = {"id": "usr1", "balance": 90.0, "name": "TestBot", "username": "testbot"}
    manifold.get_portfolio.return_value = {
        "balance": 90.0, "investmentValue": 0.0, "totalPnl": -10.0
    }
    manifold.get_positions.return_value = []
    manifold.search_markets.return_value = []

    brave = AsyncMock()
    llm = AsyncMock()
    ws = AsyncMock()

    await db.insert_event(BotEvent(
        level="info",
        message="LOW_MANA_APPEAL_POSTED post=post123 balance=M$90.00",
    ))

    trader = Trader(
        manifold=manifold,
        brave=brave,
        llm=llm,
        db=db,
        ws_manager=ws,
        low_mana_threshold=100.0,
        low_mana_beg_cooldown_minutes=720,
    )

    await trader.run_cycle()

    llm.generate_low_mana_appeal.assert_not_called()
    manifold.create_post.assert_not_called()


async def test_trader_does_not_sell_losing_position_without_explicit_downtrend_thesis(db):
    manifold = AsyncMock()
    manifold.get_me.return_value = {"id": "usr1", "balance": 1000.0}
    manifold.get_portfolio.return_value = {
        "balance": 1000.0, "investmentValue": 100.0, "totalPnl": -20.0
    }
    manifold.get_positions.return_value = [{
        "contractId": "mkt1",
        "outcome": "YES",
        "net_shares": 100.0,
        "total_spent": 60.0,
        "question": "Will AGI arrive by 2027?",
        "url": "https://manifold.markets/test",
    }]
    manifold.get_market.return_value = {
        "isResolved": False,
        "probability": 0.40,
        "question": "Will AGI arrive by 2027?",
        "url": "https://manifold.markets/test",
        "closeTime": int(datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
    }
    manifold.search_markets.return_value = []

    brave = AsyncMock()
    brave.search_and_summarize.return_value = "Some negative evidence, but nothing conclusive."

    llm = AsyncMock()
    llm.decide_sell.return_value = {
        "action": "SELL",
        "confidence": 0.74,
        "reasoning": "Momentum looks weak.",
        "expects_further_move_against_position": False,
    }

    ws = AsyncMock()

    trader = Trader(
        manifold=manifold,
        brave=brave,
        llm=llm,
        db=db,
        ws_manager=ws,
    )

    await trader.run_cycle()

    manifold.sell_shares.assert_not_called()


async def test_trader_can_sell_losing_position_with_explicit_downtrend_thesis(db):
    manifold = AsyncMock()
    manifold.get_me.return_value = {"id": "usr1", "balance": 1000.0}
    manifold.get_portfolio.return_value = {
        "balance": 1000.0, "investmentValue": 100.0, "totalPnl": -20.0
    }
    manifold.get_positions.return_value = [{
        "contractId": "mkt1",
        "outcome": "YES",
        "net_shares": 100.0,
        "total_spent": 60.0,
        "question": "Will AGI arrive by 2027?",
        "url": "https://manifold.markets/test",
    }]
    market_data = {
        "isResolved": False,
        "probability": 0.40,
        "question": "Will AGI arrive by 2027?",
        "url": "https://manifold.markets/test",
        "closeTime": int(datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
    }
    manifold.get_market.side_effect = [market_data, market_data]
    manifold.sell_shares.return_value = {"saleValue": 40.0}
    manifold.search_markets.return_value = []

    brave = AsyncMock()
    brave.search_and_summarize.return_value = "Negative evidence remains strong and worsening."

    llm = AsyncMock()
    llm.decide_sell.return_value = {
        "action": "SELL",
        "confidence": 0.82,
        "reasoning": "The evidence suggests the probability will keep falling.",
        "expects_further_move_against_position": True,
    }

    ws = AsyncMock()

    trader = Trader(
        manifold=manifold,
        brave=brave,
        llm=llm,
        db=db,
        ws_manager=ws,
    )

    await trader.run_cycle()

    manifold.sell_shares.assert_called_once_with("mkt1", "YES", 100.0)
