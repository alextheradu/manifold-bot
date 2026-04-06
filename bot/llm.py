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

Respond with ONLY valid JSON:
{
  "action": "SELL" | "HOLD",
  "confidence": 0.0–1.0,
  "reasoning": "explanation of your decision"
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
        return json.loads(raw)

    async def decide(
        self,
        market_question: str,
        current_probability: float,
        search_context: str,
    ) -> LLMDecision:
        user_msg = USER_TEMPLATE.format(
            question=market_question,
            probability=current_probability,
            search_context=search_context,
        )
        completion = await self._openai.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.3,
            max_tokens=1024,
        )
        data = self._parse_json_response(completion.choices[0].message.content)
        return LLMDecision(
            action=TradeAction(data["action"]),
            outcome=BetOutcome(data["outcome"]) if data.get("outcome") else None,
            confidence=float(data["confidence"]),
            edge=float(data["edge"]),
            reasoning=data["reasoning"],
        )

    async def decide_sell(
        self,
        market_question: str,
        outcome: str,
        shares: float,
        entry_prob: float,
        current_prob: float,
        hours_left: float,
        search_context: str,
    ) -> dict:
        # P&L from perspective of the position: YES shares gain when prob rises, NO shares gain when prob falls
        if outcome == "YES":
            pnl_pct = (current_prob - entry_prob) / entry_prob if entry_prob > 0 else 0.0
        else:
            pnl_pct = (entry_prob - current_prob) / (1 - entry_prob) if entry_prob < 1 else 0.0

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
        completion = await self._openai.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": SELL_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.3,
            max_tokens=512,
        )
        data = self._parse_json_response(completion.choices[0].message.content)
        return {"action": data["action"], "confidence": float(data["confidence"]), "reasoning": data["reasoning"]}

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
        completion = await self._openai.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": LOW_MANA_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.8,
            max_tokens=400,
        )
        data = self._parse_json_response(completion.choices[0].message.content)
        return {
            "title": data["title"].strip(),
            "body": data["body"].strip(),
        }
