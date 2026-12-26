import os
from typing import List, Tuple
import httpx
from app.schemas import MarketQuote


async def get_market_quotes(query: str) -> Tuple[str, str, List[MarketQuote]]:
    """Queries Wine Labs API if configured; otherwise returns illustrative EU trade comps."""
    api_key = os.getenv("WINELABS_API_KEY", "").strip()
    base_url = os.getenv("WINELABS_API_BASE_URL", "https://winelabs.ai/api").rstrip("/")

    if api_key:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{base_url}/markets/search",
                    params={"q": query},
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    quotes = [
                        MarketQuote(
                            channel="merchant",
                            seller=item.get("merchant", "Trade Merchant"),
                            region=item.get("country", "EU"),
                            vintage=int(item.get("vintage") or 2020),
                            format_ml=int(item.get("format_ml") or 750),
                            price_eur_750ml=float(item.get("price_eur_750ml", item.get("price", 0))),
                            availability=item.get("availability", "Feed live"),
                        )
                        for item in data.get("offers", [])[:6]
                    ]
                    if quotes:
                        return (
                            data.get("canonical_name", query),
                            data.get("lwin") or "LWIN-LIVE",
                            quotes,
                        )
        except Exception:
            pass

    quotes = [
        MarketQuote(
            channel="merchant",
            seller="Cantina Trade Torino",
            region="IT",
            vintage=2020,
            format_ml=750,
            price_eur_750ml=242.0,
            availability="24 bt in stock",
        ),
        MarketQuote(
            channel="exchange",
            seller="EU Exchange Mid",
            region="EU/UK",
            vintage=2020,
            format_ml=750,
            price_eur_750ml=259.0,
            availability="Orderbook active",
        ),
        MarketQuote(
            channel="auction",
            seller="Nordic Fine Wine Lots",
            region="SE",
            vintage=2020,
            format_ml=750,
            price_eur_750ml=276.0,
            availability="Hammer + buyer fee",
        ),
        MarketQuote(
            channel="on_trade",
            seller="Milan Retail Benchmark",
            region="IT",
            vintage=2020,
            format_ml=750,
            price_eur_750ml=398.0,
            availability="Shelf reference",
        ),
    ]
    return ("Tenuta San Guido, Sassicaia (Sample Comp)", "LWIN1014820-2020", quotes)
