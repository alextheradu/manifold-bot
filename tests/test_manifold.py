import pytest
import respx
import httpx
from bot.manifold import ManifoldClient


FAKE_MARKET = {
    "id": "mkt1",
    "question": "Will AGI arrive by 2027?",
    "url": "https://manifold.markets/test/agi-2027",
    "probability": 0.32,
    "volume": 5000.0,
    "closeTime": 1800000000000,
    "creatorUsername": "testuser",
}

FAKE_USER = {
    "id": "usr1",
    "balance": 1234.56,
    "name": "TestBot",
}

FAKE_PORTFOLIO = {
    "balance": 1234.56,
    "investmentValue": 300.0,
    "totalPnl": 45.0,
}


@respx.mock
async def test_get_me():
    respx.get("https://api.manifold.markets/v0/me").mock(
        return_value=httpx.Response(200, json=FAKE_USER)
    )
    client = ManifoldClient(api_key="test-key")
    user = await client.get_me()
    await client.close()
    assert user["balance"] == 1234.56


@respx.mock
async def test_search_markets():
    respx.get("https://api.manifold.markets/v0/search-markets").mock(
        return_value=httpx.Response(200, json=[FAKE_MARKET])
    )
    client = ManifoldClient(api_key="test-key")
    markets = await client.search_markets(sort="liquidity", limit=10)
    await client.close()
    assert len(markets) == 1
    assert markets[0].probability == 0.32


@respx.mock
async def test_place_bet():
    respx.post("https://api.manifold.markets/v0/bet").mock(
        return_value=httpx.Response(200, json={"betId": "bet123", "shares": 22.5, "amount": 10.0})
    )
    client = ManifoldClient(api_key="test-key")
    result = await client.place_bet(contract_id="mkt1", outcome="YES", amount=10.0)
    await client.close()
    assert result["betId"] == "bet123"


@respx.mock
async def test_create_post():
    respx.post("https://api.manifold.markets/v0/create-post").mock(
        return_value=httpx.Response(200, json={"post": {"id": "post123"}})
    )
    client = ManifoldClient(api_key="test-key")
    result = await client.create_post(
        title="Need mana",
        content={"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "please donate mana"}]}]},
    )
    await client.close()
    assert result["post"]["id"] == "post123"


@respx.mock
async def test_get_portfolio():
    respx.get("https://api.manifold.markets/v0/get-user-portfolio").mock(
        return_value=httpx.Response(200, json=FAKE_PORTFOLIO)
    )
    client = ManifoldClient(api_key="test-key")
    portfolio = await client.get_portfolio(user_id="usr1")
    await client.close()
    assert portfolio["investmentValue"] == 300.0
