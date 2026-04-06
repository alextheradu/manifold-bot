import httpx
from datetime import datetime
from bot.models import MarketSnapshot

MANIFOLD_BASE = "https://api.manifold.markets/v0"


class ManifoldClient:
    def __init__(self, api_key: str):
        self._headers = {"Authorization": f"Key {api_key}"}
        self._client = httpx.AsyncClient(headers=self._headers, timeout=30.0)

    async def get_me(self) -> dict:
        r = await self._client.get(f"{MANIFOLD_BASE}/me")
        r.raise_for_status()
        return r.json()

    async def get_portfolio(self, user_id: str) -> dict:
        r = await self._client.get(
            f"{MANIFOLD_BASE}/get-user-portfolio",
            params={"userId": user_id},
        )
        r.raise_for_status()
        return r.json()

    async def search_markets(
        self,
        sort: str = "liquidity",
        filter: str = "open",
        contract_type: str = "BINARY",
        limit: int = 20,
    ) -> list[MarketSnapshot]:
        r = await self._client.get(
            f"{MANIFOLD_BASE}/search-markets",
            params={
                "sort": sort,
                "filter": filter,
                "contractType": contract_type,
                "limit": limit,
            },
        )
        r.raise_for_status()
        markets = []
        for m in r.json():
            close_ts = m.get("closeTime")
            markets.append(MarketSnapshot(
                id=m["id"],
                question=m["question"],
                url=m.get("url", ""),
                probability=m.get("probability", 0.5),
                volume=m.get("volume", 0.0),
                close_time=datetime.utcfromtimestamp(close_ts / 1000) if close_ts else None,
                creator_username=m.get("creatorUsername", ""),
            ))
        return markets

    async def place_bet(
        self,
        contract_id: str,
        outcome: str,
        amount: float,
    ) -> dict:
        r = await self._client.post(
            f"{MANIFOLD_BASE}/bet",
            json={"contractId": contract_id, "outcome": outcome, "amount": amount},
        )
        r.raise_for_status()
        return r.json()

    async def create_post(self, title: str, content: dict, visibility: str = "public") -> dict:
        r = await self._client.post(
            f"{MANIFOLD_BASE}/create-post",
            json={"title": title, "content": content, "visibility": visibility},
        )
        r.raise_for_status()
        return r.json()

    async def get_bets(self, user_id: str, limit: int = 50) -> list[dict]:
        r = await self._client.get(
            f"{MANIFOLD_BASE}/bets",
            params={"userId": user_id, "limit": limit},
        )
        r.raise_for_status()
        return r.json()

    async def get_positions(self, user_id: str) -> list[dict]:
        """Aggregate bets into net positions per market (only markets with shares remaining)."""
        bets = await self.get_bets(user_id, limit=500)
        # Group by contractId + outcome
        from collections import defaultdict
        groups: dict[tuple, dict] = defaultdict(lambda: {
            "contractId": "", "question": "", "url": "",
            "outcome": "", "net_shares": 0.0, "total_spent": 0.0, "bet_count": 0,
        })
        for bet in bets:
            if bet.get("isRedemption"):
                continue
            key = (bet["contractId"], bet.get("outcome", "YES"))
            g = groups[key]
            g["contractId"] = bet["contractId"]
            g["question"] = bet.get("contractQuestion", "")
            g["url"] = bet.get("contractUrl", "")
            g["outcome"] = bet.get("outcome", "YES")
            shares = bet.get("shares", 0.0)
            amount = bet.get("amount", 0.0)
            if bet.get("isSold") or amount < 0:
                g["net_shares"] -= abs(shares)
                g["total_spent"] -= abs(amount)
            else:
                g["net_shares"] += shares
                g["total_spent"] += amount
            g["bet_count"] += 1
        # Only return positions with meaningful shares remaining
        return [g for g in groups.values() if g["net_shares"] > 1.0]

    async def get_market(self, contract_id: str) -> dict:
        r = await self._client.get(f"{MANIFOLD_BASE}/market/{contract_id}")
        r.raise_for_status()
        return r.json()

    async def sell_shares(self, contract_id: str, outcome: str, shares: float) -> dict:
        r = await self._client.post(
            f"{MANIFOLD_BASE}/market/{contract_id}/sell",
            json={"outcome": outcome, "shares": shares},
        )
        r.raise_for_status()
        return r.json()

    async def close(self):
        await self._client.aclose()
