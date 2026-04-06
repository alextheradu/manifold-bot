import httpx


class BraveSearchClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://search.hackclub.com/res/v1/web/search",
    ):
        self._search_url = self._normalize_search_url(base_url)
        self._headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }
        if api_key:
            self._headers["X-Subscription-Token"] = api_key
        self._client = httpx.AsyncClient(headers=self._headers, timeout=15.0)

    @staticmethod
    def _normalize_search_url(base_url: str) -> str:
        normalized = base_url.rstrip("/")
        if normalized.endswith("/web/search"):
            return normalized
        return f"{normalized}/web/search"

    async def search(self, query: str, count: int = 5) -> list[dict]:
        r = await self._client.get(
            self._search_url,
            params={"q": query, "count": count, "text_decorations": False},
        )
        r.raise_for_status()
        data = r.json()
        results = data.get("web", {}).get("results", [])
        return [
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "description": item.get("description", ""),
            }
            for item in results
        ]

    async def search_and_summarize(self, query: str, count: int = 5) -> str:
        results = await self.search(query, count=count)
        if not results:
            return f"No search results found for: {query}"
        lines = [f"Search results for '{query}':"]
        for i, r in enumerate(results, 1):
            lines.append(f"{i}. {r['title']}")
            lines.append(f"   {r['description']}")
            lines.append(f"   URL: {r['url']}")
        return "\n".join(lines)

    async def close(self):
        await self._client.aclose()
