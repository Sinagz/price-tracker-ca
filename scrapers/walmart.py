"""Walmart.ca scraper — requests/BS4 with automatic Playwright fallback."""
from __future__ import annotations

import json
import logging
import re
from typing import Optional

from bs4 import BeautifulSoup

from .base import BaseScraper, PriceResult, parse_price
from . import playwright_fallback as pw

logger = logging.getLogger(__name__)

_SELECTORS = [
    "[itemprop='price']",
    "[data-testid='price-wrap'] span",
    "span.price-characteristic",
    ".prod-PriceHero span",
    ".price-display",
]

_PW_SELECTORS = [
    "[data-testid='price-wrap'] span",
    "[itemprop='price']",
    "span.price-characteristic",
    "[data-automation='product-price']",
    ".price-display",
]

_BOT_SIGNALS = ["Verify Your Identity", "Bot Protection Page", "Access Denied"]


class WalmartScraper(BaseScraper):
    site = "walmart"

    def scrape(self, url: str) -> Optional[PriceResult]:
        html = self.get_page(url)

        if html:
            # Detect bot protection / CAPTCHA pages
            if any(sig in html[:2000] for sig in _BOT_SIGNALS):
                logger.warning("walmart: bot protection page — trying Playwright fallback")
            else:
                soup = BeautifulSoup(html, "lxml")

                # Next.js JSON blob (most reliable when available)
                next_data = soup.find("script", {"id": "__NEXT_DATA__"})
                if next_data:
                    try:
                        data = json.loads(next_data.string or "")
                        price = _extract_from_next_data(data)
                        if price:
                            logger.debug("walmart: $%.2f from __NEXT_DATA__", price)
                            return PriceResult(site=self.site, price=price, url=url)
                    except (json.JSONDecodeError, KeyError):
                        pass

                el = soup.find(attrs={"itemprop": "price"})
                if el:
                    price = parse_price(el.get("content") or el.get_text())
                    if price:
                        return PriceResult(site=self.site, price=price, url=url)

                for selector in _SELECTORS:
                    el = soup.select_one(selector)
                    if el:
                        price = parse_price(el.get("content") or el.get_text())
                        if price:
                            logger.debug("walmart: $%.2f via '%s'", price, selector)
                            return PriceResult(site=self.site, price=price, url=url)

                logger.warning("walmart: no price in HTML — trying Playwright fallback")

        # Bot page or no price found — try Playwright
        if pw.is_available():
            return pw.scrape_with_playwright(url, self.site, _PW_SELECTORS, wait_ms=4000)

        logger.warning("walmart: blocked and Playwright not available: %s", url)
        return None


def _extract_from_next_data(data: dict) -> Optional[float]:
    try:
        props = data["props"]["pageProps"]
        for path in [
            ("initialData", "data", "product", "priceInfo", "currentPrice", "price"),
            ("product", "priceInfo", "currentPrice", "price"),
        ]:
            node = props
            for key in path:
                node = node[key]
            return float(node)
    except (KeyError, TypeError, ValueError):
        pass

    text = json.dumps(data)
    match = re.search(r'"currentPrice"\s*:\s*\{[^}]*"price"\s*:\s*([\d.]+)', text)
    if match:
        return float(match.group(1))
    return None
