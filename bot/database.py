import json
from datetime import datetime
import aiosqlite
from bot.models import TradeRecord, ThinkingEntry, BalanceSnapshot, BotEvent


class Database:
    def __init__(self, path: str):
        self.path = path
        self._conn: aiosqlite.Connection | None = None

    async def init(self):
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                market_id TEXT NOT NULL,
                market_question TEXT NOT NULL,
                market_url TEXT NOT NULL,
                action TEXT NOT NULL,
                outcome TEXT,
                amount REAL NOT NULL,
                probability_at_trade REAL NOT NULL,
                shares REAL,
                bet_id TEXT,
                pnl REAL,
                executed_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS thinking_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                market_id TEXT NOT NULL,
                market_question TEXT NOT NULL,
                search_queries TEXT NOT NULL,
                search_summary TEXT NOT NULL,
                reasoning TEXT NOT NULL,
                decision TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS balance_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                balance REAL NOT NULL,
                portfolio_value REAL NOT NULL,
                total_pnl REAL NOT NULL,
                recorded_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)
        await self._conn.commit()

    async def close(self):
        if self._conn:
            await self._conn.close()

    async def insert_trade(self, record: TradeRecord) -> int:
        cursor = await self._conn.execute(
            """INSERT INTO trades
               (market_id, market_question, market_url, action, outcome, amount,
                probability_at_trade, shares, bet_id, pnl, executed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (record.market_id, record.market_question, record.market_url,
             record.action.value, record.outcome.value if record.outcome else None,
             record.amount, record.probability_at_trade, record.shares,
             record.bet_id, record.pnl,
             record.executed_at.isoformat()),
        )
        await self._conn.commit()
        return cursor.lastrowid

    async def get_recent_trades(self, limit: int = 50) -> list[dict]:
        cursor = await self._conn.execute(
            "SELECT * FROM trades ORDER BY executed_at DESC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def insert_thinking(self, entry: ThinkingEntry) -> int:
        cursor = await self._conn.execute(
            """INSERT INTO thinking_log
               (market_id, market_question, search_queries, search_summary,
                reasoning, decision, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (entry.market_id, entry.market_question,
             json.dumps(entry.search_queries), entry.search_summary,
             entry.reasoning, entry.decision.value,
             entry.created_at.isoformat()),
        )
        await self._conn.commit()
        return cursor.lastrowid

    async def get_recent_thinking(self, limit: int = 20) -> list[dict]:
        cursor = await self._conn.execute(
            "SELECT * FROM thinking_log ORDER BY created_at DESC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        result = []
        for row in rows:
            d = dict(row)
            d["search_queries"] = json.loads(d["search_queries"])
            result.append(d)
        return result

    async def insert_balance_snapshot(self, snap: BalanceSnapshot):
        await self._conn.execute(
            """INSERT INTO balance_history (balance, portfolio_value, total_pnl, recorded_at)
               VALUES (?, ?, ?, ?)""",
            (snap.balance, snap.portfolio_value, snap.total_pnl,
             snap.recorded_at.isoformat()),
        )
        await self._conn.commit()

    async def get_latest_balance(self) -> dict | None:
        cursor = await self._conn.execute(
            "SELECT * FROM balance_history ORDER BY recorded_at DESC LIMIT 1"
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def get_balance_history(self, limit: int = 100) -> list[dict]:
        cursor = await self._conn.execute(
            "SELECT * FROM balance_history ORDER BY recorded_at ASC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def insert_event(self, event: BotEvent):
        await self._conn.execute(
            "INSERT INTO events (level, message, created_at) VALUES (?, ?, ?)",
            (event.level, event.message, event.created_at.isoformat()),
        )
        await self._conn.commit()

    async def get_recent_events(self, limit: int = 50) -> list[dict]:
        cursor = await self._conn.execute(
            "SELECT * FROM events ORDER BY created_at DESC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def has_event_since(self, message_prefix: str, since: datetime) -> bool:
        cursor = await self._conn.execute(
            """
            SELECT 1
            FROM events
            WHERE message LIKE ? AND created_at >= ?
            LIMIT 1
            """,
            (f"{message_prefix}%", since.isoformat()),
        )
        row = await cursor.fetchone()
        return row is not None
