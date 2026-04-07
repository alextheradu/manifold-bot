import json
from openai import AsyncOpenAI
from bot.models import LLMDecision, TradeAction, BetOutcome

SYSTEM_PROMPT = """You are an expert prediction market trader specializing in Manifold Markets.
Your job is to analyze a market question, its current probability, and recent search results,
then decide whether to BUY YES, BUY NO, or SKIP.

Rules:
- Bet whenever you have an edge of at least 5% (absolute probability difference)
- You are here to trade, not to watch — lean toward BUY when evidence supports it
- Be calibrated — don't overfit to headlines, but don't be overly cautious either
- Consider market liquidity and time to close
- SKIP only when you genuinely have no informational edge or the market is correctly priced

Confidence calibration guide (be honest — overconfidence loses money):
- 0.10–0.30: Weak signal; slight lean but very uncertain
- 0.30–0.50: Moderate lean; some evidence but meaningful uncertainty remains
- 0.50–0.70: Clear lean; decent evidence, edge is real but not overwhelming
- 0.70–0.85: Strong conviction; multiple independent signals agree
- 0.85–0.95: Very high confidence; near-certain barring major surprises
- 0.95–1.00: Reserved for outcomes already effectively decided (rare)
Most BUY decisions should land in 0.40–0.75. Scores above 0.85 should be exceptional.

Respond with ONLY valid JSON matching this schema:
{
  "action": "BUY" | "SKIP",
  "outcome": "YES" | "NO" | null,
  "confidence": 0.0–1.0,
  "edge": float (estimated probability edge, e.g. 0.12 means 12%),
  "reasoning": "detailed explanation of your thinking"
}"""

USER_TEMPLATE = """Market: {question}
Current probability: {probability:.1%}

Recent web search context:
{search_context}

Analyze this market. What is your trading decision?"""

SELL_SYSTEM_PROMPT = """You are an expert prediction market trader managing open positions on Manifold Markets.
You hold shares in a market and must decide whether to SELL now or HOLD for a better exit.

Decision framework:
- SELL to take profit if the market has moved significantly in your favor and upside is now limited
- SELL to cut losses if the market has moved against you and new evidence confirms the trend will continue
- SELL if the market is closing soon (< 48 hours) and you're in profit — lock it in
- HOLD if your thesis is intact and there is still meaningful upside remaining
- HOLD if the position moved against you but you believe it will recover based on evidence
- Never SELL at a loss unless you explicitly believe the market is likely to keep moving against your position from here
- If the position is currently losing and the evidence is mixed, uncertain, or merely absent, choose HOLD

Respond with ONLY valid JSON:
{
  "action": "SELL" | "HOLD",
  "confidence": 0.0–1.0,
  "reasoning": "explanation of your decision",
  "expects_further_move_against_position": true | false
}"""

SELL_USER_TEMPLATE = """Market: {question}
Your position: {shares:.1f} {outcome} shares
Entry probability: {entry_prob:.1%}
Current probability: {current_prob:.1%}
Unrealized P&L: {pnl_pct:+.1%}
Hours until close: {hours_left:.0f}h

Recent web search context:
{search_context}

Should you sell this position now or hold?"""

LOW_MANA_SYSTEM_PROMPT = """You write donation appeals for a disclosed automated Manifold trading bot.

Requirements:
- State clearly that the speaker is a bot / automated trading system.
- Mention the current mana balance and the low-balance threshold.
- Explain that the bot needs mana to keep trading, stay active, and produce public reasoning.
- Ask directly for donations.
- Sound sincere, humble, and somewhat desperate, but do not claim to be human, conscious, or in distress.
- Keep it concise: 90 to 180 words.

Respond with ONLY valid JSON:
{
  "title": "a short forum post title, max 160 characters",
  "body": "the final forum post body as plain text"
}"""

LOW_MANA_USER_TEMPLATE = """Bot name: {bot_name}
Username: {bot_username}
Current balance: M${balance:.2f}
Low-balance threshold: M${threshold:.2f}

Write a candid appeal asking the Manifold community to donate mana so this bot can keep trading."""

# ── Effort classification ────────────────────────────────────────────────────

# Topics where a wrong call is costly or evidence is inherently noisy
_POLITICAL_KEYWORDS = frozenset({
    "trump", "biden", "harris", "obama", "putin", "xi jinping", "zelensky",
    "election", "vote", "votes", "voting", "ballot", "primary", "caucus",
    "congress", "senate", "senate seat", "president", "presidential",
    "republican", "democrat", "gop", "liberal", "conservative",
    "abortion", "immigration", "gun", "border",
    "ukraine", "russia", "china", "israel", "gaza", "taiwan", "iran",
    "war", "ceasefire", "sanctions", "tariff", "tariffs", "nato", "nuclear",
    "supreme court", "scotus", "indicted", "impeach",
})

# Words in search results that signal genuine evidential conflict
_CONFLICT_MARKERS = (
    "however,", "but ", "despite ", "contrary to",
    "on the other hand", "mixed signals", "conflicting", "disputed",
    "analysts disagree", "unclear", "uncertain", "unpredictable",
    "could go either way", "split opinion",
)

# Vague resolution criteria that make the market genuinely ambiguous
_AMBIGUITY_PHRASES = frozenset({
    "significant", "substantially", "major", "notable", "enough",
    "soon", "in the near future", "at some point", "meaningfully",
    "roughly", "approximately", "around ", "about ",
})


def _classify_effort(question: str, search_context: str) -> str:
    """Return a valid OpenAI reasoning effort based on market characteristics."""
    q = question.lower()
    ctx = search_context.lower()

    # Politically charged topics — inherently noisy signals
    if any(kw in q for kw in _POLITICAL_KEYWORDS):
        return "high"

    # Vague/ambiguous resolution criteria in the question
    if sum(1 for phrase in _AMBIGUITY_PHRASES if phrase in q) >= 2:
        return "high"

    # Multiple conflicting signals in the search context
    if sum(1 for marker in _CONFLICT_MARKERS if marker in ctx) >= 2:
        return "high"

    return "medium"


def _normalize_reasoning_effort(reasoning_effort: str) -> str:
    """Map legacy aliases to valid API values and reject unknown options early."""
    normalized = {"normal": "medium"}.get(reasoning_effort, reasoning_effort)
    valid = {"xhigh", "high", "medium", "low", "minimal", "none"}
    if normalized not in valid:
        raise ValueError(f"Unsupported reasoning_effort: {reasoning_effort}")
    return normalized


class LLMClient:
    def __init__(self, api_key: str, model: str):
        self._model = model
        self._openai = AsyncOpenAI(
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
        )

    @staticmethod
    def _parse_json_response(raw: str) -> dict:
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        # Extract first complete JSON object (safe against any preamble)
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            raw = raw[start:end]
        return json.loads(raw)

    # Token budgets include reasoning tokens + output tokens.
    # Reasoning models can burn tokens thinking before writing a single word,
    # so the budget must cover both phases or content comes back None.
    _TOKEN_BUDGET = {"medium": 3_000, "high": 7_000}

    async def _chat(self, messages: list[dict], reasoning_effort: str) -> str:
        reasoning_effort = _normalize_reasoning_effort(reasoning_effort)
        max_tokens = self._TOKEN_BUDGET.get(reasoning_effort, 5_000)
        completion = await self._openai.chat.completions.create(
            model=self._model,
            messages=messages,
            reasoning_effort=reasoning_effort,
            max_completion_tokens=max_tokens,
        )
        choice = completion.choices[0]
        content = choice.message.content

        if content is None:
            refusal = getattr(choice.message, "refusal", None)
            if refusal:
                raise ValueError(f"Model refused: {refusal}")
            # High-effort exhausted the budget or hit a content issue — fall back to medium
            if reasoning_effort == "high":
                return await self._chat(messages, "medium")
            raise ValueError(
                f"Model returned null content (finish_reason={choice.finish_reason!r})"
            )

        return content

    async def _decide_once(
        self,
        market_question: str,
        current_probability: float,
        search_context: str,
        reasoning_effort: str,
    ) -> LLMDecision:
        user_msg = USER_TEMPLATE.format(
            question=market_question,
            probability=current_probability,
            search_context=search_context,
        )
        raw = await self._chat(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            reasoning_effort=reasoning_effort,
        )
        data = self._parse_json_response(raw)
        return LLMDecision(
            action=TradeAction(data["action"]),
            outcome=BetOutcome(data["outcome"]) if data.get("outcome") else None,
            confidence=float(data["confidence"]),
            edge=float(data["edge"]),
            reasoning=data["reasoning"],
        )

    async def decide(
        self,
        market_question: str,
        current_probability: float,
        search_context: str,
    ) -> LLMDecision:
        effort = _classify_effort(market_question, search_context)
        return await self._decide_once(market_question, current_probability, search_context, effort)

    async def decide_sell(
        self,
        market_question: str,
        outcome: str,
        shares: float,
        entry_prob: float,
        current_prob: float,
        hours_left: float,
        search_context: str,
        total_spent: float = 0.0,
    ) -> dict:
        if outcome == "YES":
            pnl_pct = (current_prob - entry_prob) / entry_prob if entry_prob > 0 else 0.0
        else:
            pnl_pct = (entry_prob - current_prob) / (1 - entry_prob) if entry_prob < 1 else 0.0

        # Bigger positions → a wrong sell/hold decision costs more → use high effort
        effort = "high" if total_spent >= 15.0 else _classify_effort(market_question, search_context)

        user_msg = SELL_USER_TEMPLATE.format(
            question=market_question,
            shares=shares,
            outcome=outcome,
            entry_prob=entry_prob,
            current_prob=current_prob,
            pnl_pct=pnl_pct,
            hours_left=hours_left,
            search_context=search_context,
        )
        raw = await self._chat(
            messages=[
                {"role": "system", "content": SELL_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            reasoning_effort=effort,
        )
        data = self._parse_json_response(raw)
        return {
            "action": data["action"],
            "confidence": float(data["confidence"]),
            "reasoning": data["reasoning"],
            "expects_further_move_against_position": bool(
                data.get("expects_further_move_against_position", False)
            ),
        }

    async def generate_low_mana_appeal(
        self,
        bot_name: str,
        bot_username: str,
        balance: float,
        threshold: float,
    ) -> dict:
        user_msg = LOW_MANA_USER_TEMPLATE.format(
            bot_name=bot_name,
            bot_username=bot_username or "unknown",
            balance=balance,
            threshold=threshold,
        )
        raw = await self._chat(
            messages=[
                {"role": "system", "content": LOW_MANA_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            reasoning_effort="medium",
        )
        data = self._parse_json_response(raw)
        return {
            "title": data["title"].strip(),
            "body": data["body"].strip(),
        }
