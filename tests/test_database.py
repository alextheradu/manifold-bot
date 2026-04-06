import pytest
from bot.models import TradeRecord, ThinkingEntry, BalanceSnapshot, BotEvent, TradeAction, BetOutcome


async def test_insert_and_fetch_trade(db):
    record = TradeRecord(
        market_id="abc123",
        market_question="Will X happen?",
        market_url="https://manifold.markets/test",
        action=TradeAction.BUY,
        outcome=BetOutcome.YES,
        amount=10.0,
        probability_at_trade=0.45,
    )
    trade_id = await db.insert_trade(record)
    assert trade_id > 0
    trades = await db.get_recent_trades(limit=10)
    assert len(trades) == 1
    assert trades[0]["market_id"] == "abc123"


async def test_insert_and_fetch_thinking(db):
    entry = ThinkingEntry(
        market_id="abc123",
        market_question="Will X happen?",
        search_queries=["X news 2026", "X latest"],
        search_summary="Recent news shows X is likely.",
        reasoning="Given probability 45% but news shows 60%+ likelihood, edge exists.",
        decision=TradeAction.BUY,
    )
    entry_id = await db.insert_thinking(entry)
    assert entry_id > 0
    entries = await db.get_recent_thinking(limit=5)
    assert entries[0]["reasoning"].startswith("Given probability")


async def test_balance_history(db):
    snap = BalanceSnapshot(balance=1000.0, portfolio_value=1050.0, total_pnl=50.0)
    await db.insert_balance_snapshot(snap)
    latest = await db.get_latest_balance()
    assert latest["balance"] == 1000.0
    assert latest["total_pnl"] == 50.0


async def test_events(db):
    event = BotEvent(level="info", message="Cycle started")
    await db.insert_event(event)
    events = await db.get_recent_events(limit=10)
    assert events[0]["message"] == "Cycle started"
