from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel


class BetOutcome(str, Enum):
    YES = "YES"
    NO = "NO"


class TradeAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    SKIP = "SKIP"


class LLMDecision(BaseModel):
    action: TradeAction
    outcome: BetOutcome | None = None
    confidence: float  # 0.0–1.0
    edge: float  # estimated probability edge
    reasoning: str


class MarketSnapshot(BaseModel):
    id: str
    question: str
    url: str
    probability: float
    volume: float
    close_time: datetime | None
    creator_username: str


class TradeRecord(BaseModel):
    id: int | None = None
    market_id: str
    market_question: str
    market_url: str
    action: TradeAction
    outcome: BetOutcome | None
    amount: float
    probability_at_trade: float
    shares: float | None = None
    bet_id: str | None = None
    executed_at: datetime = datetime.utcnow()
    pnl: float | None = None


class ThinkingEntry(BaseModel):
    id: int | None = None
    market_id: str
    market_question: str
    search_queries: list[str]
    search_summary: str
    reasoning: str
    decision: TradeAction
    created_at: datetime = datetime.utcnow()


class BalanceSnapshot(BaseModel):
    id: int | None = None
    balance: float
    portfolio_value: float
    total_pnl: float
    recorded_at: datetime = datetime.utcnow()


class BotEvent(BaseModel):
    id: int | None = None
    level: str  # "info" | "trade" | "error"
    message: str
    created_at: datetime = datetime.utcnow()


class DashboardState(BaseModel):
    balance: float
    portfolio_value: float
    total_pnl: float
    open_positions: list[dict[str, Any]]
    recent_trades: list[dict[str, Any]]
    recent_thinking: list[dict[str, Any]]
    recent_events: list[dict[str, Any]]
    bot_status: str  # "idle" | "running" | "error"
    next_run_at: datetime | None
