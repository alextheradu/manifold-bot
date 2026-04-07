from datetime import datetime, timedelta, timezone
from bot.manifold import ManifoldClient
from bot.brave_search import BraveSearchClient
from bot.llm import LLMClient
from bot.database import Database
from bot.ws_manager import WebSocketManager
from bot.models import (
    TradeAction, BetOutcome, TradeRecord, ThinkingEntry,
    BalanceSnapshot, BotEvent
)


class Trader:
    def __init__(
        self,
        manifold: ManifoldClient,
        brave: BraveSearchClient,
        llm: LLMClient,
        db: Database,
        ws_manager: WebSocketManager,
        max_bet: float = 25.0,
        max_turn_bet: float = 100.0,
        min_edge: float = 0.05,
        low_mana_threshold: float = 100.0,
        low_mana_beg_cooldown_minutes: int = 720,
    ):
        self.manifold = manifold
        self.brave = brave
        self.llm = llm
        self.db = db
        self.ws = ws_manager
        self.max_bet = max_bet
        self.max_turn_bet = max_turn_bet
        self.min_edge = min_edge
        self.low_mana_threshold = low_mana_threshold
        self.low_mana_beg_cooldown_minutes = low_mana_beg_cooldown_minutes

    @staticmethod
    def _plain_text_to_tiptap(text: str) -> dict:
        paragraphs = []
        for block in (part.strip() for part in text.split("\n\n")):
            if not block:
                continue
            lines = [line.strip() for line in block.splitlines() if line.strip()]
            paragraph_text = " ".join(lines)
            if not paragraph_text:
                continue
            paragraphs.append({
                "type": "paragraph",
                "content": [{"type": "text", "text": paragraph_text}],
            })

        if not paragraphs:
            paragraphs = [{
                "type": "paragraph",
                "content": [{"type": "text", "text": text.strip() or "Please donate mana."}],
            }]

        return {"type": "doc", "content": paragraphs}

    def _scale_bet(self, confidence: float) -> float:
        """Scale bet size by confidence: 0.5 → 50% of max, 1.0 → 100%."""
        raw = confidence * self.max_bet
        # Round to nearest 0.25, min 1.0
        return max(1.0, round(raw * 4) / 4)

    async def _emit(self, level: str, message: str):
        event = BotEvent(level=level, message=message)
        await self.db.insert_event(event)
        await self.ws.broadcast({"type": "event", "data": {
            "level": level,
            "message": message,
            "created_at": event.created_at.isoformat(),
        }})

    async def _maybe_post_low_mana_appeal(self, me: dict, balance: float):
        if balance >= self.low_mana_threshold:
            return

        if me.get("isBannedFromPosting"):
            await self._emit("error", "Low-balance appeal skipped because the account cannot create forum posts")
            return

        cooldown_start = datetime.now(timezone.utc) - timedelta(minutes=self.low_mana_beg_cooldown_minutes)
        already_posted = await self.db.has_event_since("LOW_MANA_APPEAL_POSTED", cooldown_start)
        if already_posted:
            return

        bot_name = me.get("name") or me.get("username") or "Manifold trading bot"
        bot_username = me.get("username", "")

        try:
            appeal = await self.llm.generate_low_mana_appeal(
                bot_name=bot_name,
                bot_username=bot_username,
                balance=balance,
                threshold=self.low_mana_threshold,
            )
            post = await self.manifold.create_post(
                title=appeal["title"],
                content=self._plain_text_to_tiptap(appeal["body"]),
            )
        except Exception as e:
            await self._emit("error", f"Low-mana appeal failed: {e}")
            return

        post_id = post.get("post", {}).get("id") or post.get("id") or "unknown"
        await self._emit(
            "info",
            "LOW_MANA_APPEAL_POSTED "
            f"post={post_id} balance=M${balance:.2f}"
        )

    async def run_cycle(self) -> dict:
        await self._emit("info", "Trading cycle started")

        me = await self.manifold.get_me()
        user_id = me["id"]
        portfolio = await self.manifold.get_portfolio(user_id)

        snap = BalanceSnapshot(
            balance=portfolio["balance"],
            portfolio_value=portfolio["balance"] + portfolio.get("investmentValue", 0),
            total_pnl=portfolio.get("totalPnl", 0),
        )
        await self.db.insert_balance_snapshot(snap)
        await self.ws.broadcast({"type": "balance", "data": {
            "balance": snap.balance,
            "portfolio_value": snap.portfolio_value,
            "total_pnl": snap.total_pnl,
        }})

        await self._maybe_post_low_mana_appeal(me=me, balance=snap.balance)

        # --- Evaluate existing positions first ---
        await self._evaluate_positions(user_id)

        # Fetch from multiple sort strategies to get a diverse candidate pool
        seen_ids: set[str] = set()
        all_markets = []
        for sort in ("liquidity", "score", "newest"):
            batch = await self.manifold.search_markets(
                sort=sort, filter="open", contract_type="BINARY", limit=40
            )
            for m in batch:
                if m.id not in seen_ids:
                    seen_ids.add(m.id)
                    all_markets.append(m)

        trades_executed = 0
        markets_analyzed = 0
        turn_spent = 0.0
        current_balance = snap.balance

        for market in all_markets:
            # Skip markets closing very soon (< 6 hours) or in the distant future (> 2 years)
            if market.close_time:
                now = datetime.now(timezone.utc)
                close = market.close_time.replace(tzinfo=timezone.utc) if market.close_time.tzinfo is None else market.close_time
                hours_left = (close - now).total_seconds() / 3600
                if hours_left < 6 or hours_left > 17520:
                    continue

            # Skip markets already near certainty (< 3% or > 97%) — no edge possible
            if market.probability < 0.03 or market.probability > 0.97:
                continue

            markets_analyzed += 1
            await self._emit("info", f"Analyzing: {market.question[:60]}...")

            # Research
            query = f"{market.question} news 2026 evidence"
            try:
                search_context = await self.brave.search_and_summarize(query, count=5)
            except Exception as e:
                await self._emit("error", f"Search failed, skipping market: {e}")
                continue

            # LLM decision
            try:
                decision = await self.llm.decide(
                    market_question=market.question,
                    current_probability=market.probability,
                    search_context=search_context,
                )
            except Exception as e:
                await self._emit("error", f"LLM decision failed, skipping market: {e}")
                continue

            # Log thinking
            thinking = ThinkingEntry(
                market_id=market.id,
                market_question=market.question,
                search_queries=[query],
                search_summary=search_context,
                reasoning=decision.reasoning,
                decision=decision.action,
            )
            await self.db.insert_thinking(thinking)
            await self.ws.broadcast({"type": "thinking", "data": {
                "market_question": market.question,
                "reasoning": decision.reasoning,
                "decision": decision.action.value,
                "confidence": decision.confidence,
                "created_at": thinking.created_at.isoformat(),
            }})

            if decision.action == TradeAction.SKIP or decision.edge < self.min_edge:
                await self._emit("info", f"SKIP {market.question[:40]}: edge {decision.edge:.2%}")
                continue

            # Execute
            bet_amount = self._scale_bet(decision.confidence)

            # Hard per-cycle spending cap — stop buying if budget exhausted
            if turn_spent + bet_amount > self.max_turn_bet:
                remaining = self.max_turn_bet - turn_spent
                await self._emit(
                    "info",
                    f"Turn budget exhausted (M${turn_spent:.0f}/M${self.max_turn_bet:.0f}). "
                    f"Sell positions next cycle to free up budget."
                )
                break

            try:
                result = await self.manifold.place_bet(
                    contract_id=market.id,
                    outcome=decision.outcome.value,
                    amount=bet_amount,
                )
                turn_spent += bet_amount
                trades_executed += 1
                trade = TradeRecord(
                    market_id=market.id,
                    market_question=market.question,
                    market_url=market.url,
                    action=TradeAction.BUY,
                    outcome=decision.outcome,
                    amount=bet_amount,
                    probability_at_trade=market.probability,
                    shares=result.get("shares"),
                    bet_id=result.get("betId"),
                )
                await self.db.insert_trade(trade)
                current_balance -= bet_amount
                await self.ws.broadcast({"type": "trade", "data": {
                    "market_question": market.question,
                    "market_url": market.url,
                    "outcome": decision.outcome.value,
                    "action": "BUY",
                    "amount": bet_amount,
                    "probability_at_trade": market.probability,
                    "executed_at": trade.executed_at.isoformat(),
                }})
                await self.ws.broadcast({"type": "balance", "data": {
                    "balance": current_balance,
                    "portfolio_value": snap.portfolio_value,
                    "total_pnl": snap.total_pnl,
                }})
                await self._emit(
                    "trade",
                    f"BET {decision.outcome.value} M${bet_amount} on: {market.question[:50]}"
                )
            except Exception as e:
                await self._emit("error", f"Bet failed for {market.id}: {e}")

        await self._emit("info", f"Cycle complete — {trades_executed} trades on {markets_analyzed} markets")
        return {"trades_executed": trades_executed, "markets_analyzed": markets_analyzed}

    async def _evaluate_positions(self, user_id: str):
        """Check all open positions and sell any the LLM recommends exiting."""
        try:
            positions = await self.manifold.get_positions(user_id)
        except Exception as e:
            await self._emit("error", f"Failed to fetch positions: {e}")
            return

        if not positions:
            return

        await self._emit("info", f"Reviewing {len(positions)} open position(s)...")

        for pos in positions:
            contract_id = pos["contractId"]
            outcome = pos["outcome"]
            net_shares = pos["net_shares"]
            total_spent = pos["total_spent"]
            entry_prob = (total_spent / net_shares) if net_shares > 0 else 0.5

            try:
                market_data = await self.manifold.get_market(contract_id)
            except Exception as e:
                await self._emit("error", f"Failed to fetch market {contract_id}: {e}")
                continue

            # Resolved markets pay out automatically — manual sell returns 403
            if market_data.get("isResolved"):
                resolution = market_data.get("resolution", "unknown")
                question = market_data.get("question", contract_id)
                await self._emit("info", f"RESOLVED ({resolution}), skipping sell: {question[:55]}")
                continue

            current_prob = market_data.get("probability", 0.5)
            question = market_data.get("question", pos.get("question", contract_id))
            url = market_data.get("url", pos.get("url", ""))

            if outcome == "YES":
                pnl_pct = (current_prob - entry_prob) / entry_prob if entry_prob > 0 else 0.0
            else:
                pnl_pct = (entry_prob - current_prob) / (1 - entry_prob) if entry_prob < 1 else 0.0

            close_ts = market_data.get("closeTime")
            now = datetime.now(timezone.utc)
            hours_left = (
                (datetime.utcfromtimestamp(close_ts / 1000).replace(tzinfo=timezone.utc) - now).total_seconds() / 3600
                if close_ts else 8760
            )

            # Search for current context on this market
            query = f"{question} latest news 2026"
            try:
                search_context = await self.brave.search_and_summarize(query, count=3)
            except Exception as e:
                await self._emit("error", f"Search failed for position {question[:40]}: {e}")
                continue

            try:
                sell_decision = await self.llm.decide_sell(
                    market_question=question,
                    outcome=outcome,
                    shares=net_shares,
                    entry_prob=entry_prob,
                    current_prob=current_prob,
                    hours_left=hours_left,
                    search_context=search_context,
                    total_spent=total_spent,
                )
            except Exception as e:
                await self._emit("error", f"LLM sell decision failed for {contract_id}: {e}")
                continue

            if (
                sell_decision["action"] == "SELL"
                and pnl_pct < 0
                and not sell_decision.get("expects_further_move_against_position", False)
            ):
                sell_decision["action"] = "HOLD"
                sell_decision["reasoning"] = (
                    f'{sell_decision["reasoning"]}\n\n'
                    "Guardrail applied: position is currently at a loss, and the model did not explicitly"
                    " say the market is likely to keep moving against this position, so the bot is holding."
                )
                await self._emit(
                    "info",
                    f"HOLD {outcome} position at a loss without explicit downtrend thesis: {question[:50]}",
                )

            # Log the thinking
            thinking = ThinkingEntry(
                market_id=contract_id,
                market_question=question,
                search_queries=[query],
                search_summary=search_context,
                reasoning=sell_decision["reasoning"],
                decision=TradeAction.SELL if sell_decision["action"] == "SELL" else TradeAction.SKIP,
            )
            await self.db.insert_thinking(thinking)
            await self.ws.broadcast({"type": "thinking", "data": {
                "market_question": f"[POSITION REVIEW] {question}",
                "reasoning": sell_decision["reasoning"],
                "decision": sell_decision["action"],
                "confidence": sell_decision["confidence"],
                "created_at": thinking.created_at.isoformat(),
            }})

            if sell_decision["action"] != "SELL":
                await self._emit("info", f"HOLD {outcome} position: {question[:50]}")
                continue

            # Re-check resolution right before executing — the market can resolve during
            # the LLM call (which may take many seconds), making the earlier guard stale.
            try:
                fresh = await self.manifold.get_market(contract_id)
                if fresh.get("isResolved"):
                    resolution = fresh.get("resolution", "?")
                    await self._emit("info", f"RESOLVED ({resolution}) between analysis and sell — Manifold will auto-pay: {question[:50]}")
                    continue
            except Exception:
                pass  # If the re-check itself fails, proceed and let sell handle it

            # Execute sell
            try:
                result = await self.manifold.sell_shares(contract_id, outcome, net_shares)
                pnl = result.get("saleValue", 0.0) - total_spent
                trade = TradeRecord(
                    market_id=contract_id,
                    market_question=question,
                    market_url=url,
                    action=TradeAction.SELL,
                    outcome=BetOutcome(outcome),
                    amount=result.get("saleValue", 0.0),
                    probability_at_trade=current_prob,
                    pnl=pnl,
                )
                await self.db.insert_trade(trade)
                await self.ws.broadcast({"type": "trade", "data": {
                    "market_question": question,
                    "market_url": url,
                    "outcome": outcome,
                    "amount": result.get("saleValue", 0.0),
                    "probability_at_trade": current_prob,
                    "executed_at": trade.executed_at.isoformat(),
                    "action": "SELL",
                    "pnl": pnl,
                }})
                # Note: sell proceeds go back to balance; broadcast a fresh snapshot
                # at cycle end. For live UI, we can't emit a balance here easily
                # since current_balance is scoped to run_cycle. Position reviews
                # happen before the main loop, so the snapshot broadcast handles it.
                pnl_str = f"M${pnl:+.2f}"
                await self._emit("trade", f"SOLD {outcome} {net_shares:.1f} shares ({pnl_str}): {question[:45]}")
            except Exception as e:
                status = getattr(getattr(e, "response", None), "status_code", None)
                if status == 403:
                    await self._emit("info", f"RESOLVED during sell — Manifold will auto-pay: {question[:50]}")
                else:
                    await self._emit("error", f"Sell failed for {contract_id}: {e}")
