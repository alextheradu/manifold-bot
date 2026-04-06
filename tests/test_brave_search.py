import respx
import httpx
from bot.brave_search import BraveSearchClient


FAKE_RESULTS = {
    "web": {
        "results": [
            {
                "title": "AGI research update 2026",
                "url": "https://example.com/agi",
                "description": "Recent advances suggest AGI closer than expected.",
            },
            {
                "title": "AI safety concerns grow",
                "url": "https://example.com/safety",
                "description": "Researchers warn about rapid capability jumps.",
            },
        ]
    }
}


@respx.mock
async def test_search_returns_formatted_results():
    base = "https://search.hackclub.com/res/v1/web/search"
    respx.get(base).mock(
        return_value=httpx.Response(200, json=FAKE_RESULTS)
    )
    client = BraveSearchClient(api_key="test-key", base_url=base)
    results = await client.search("AGI 2026 news", count=5)
    await client.close()
    assert len(results) == 2
    assert results[0]["title"] == "AGI research update 2026"
    assert "description" in results[0]


@respx.mock
async def test_search_with_custom_base_url():
    custom_base = "https://my.proxy.local/brave/v1/web/search"
    respx.get(custom_base).mock(
        return_value=httpx.Response(200, json=FAKE_RESULTS)
    )
    client = BraveSearchClient(api_key="test-key", base_url=custom_base)
    results = await client.search("test query", count=3)
    await client.close()
    assert len(results) == 2


@respx.mock
async def test_search_with_base_prefix_appends_endpoint():
    base = "https://search.hackclub.com/res/v1"
    respx.get(f"{base}/web/search").mock(
        return_value=httpx.Response(200, json=FAKE_RESULTS)
    )
    client = BraveSearchClient(api_key="test-key", base_url=base)
    results = await client.search("prefix query", count=2)
    await client.close()
    assert len(results) == 2


@respx.mock
async def test_search_summary():
    base = "https://search.hackclub.com/res/v1/web/search"
    respx.get(base).mock(
        return_value=httpx.Response(200, json=FAKE_RESULTS)
    )
    client = BraveSearchClient(api_key="test-key", base_url=base)
    summary = await client.search_and_summarize("AGI 2026")
    await client.close()
    assert "AGI research update 2026" in summary
    assert "AI safety concerns grow" in summary
