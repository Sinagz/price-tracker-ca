"""BestBuy.ca scraper — requests/BS4 with automatic Playwright fallback."""
from __future__ import annotations

import logging
import re
from typing import Optional

from bs4 import BeautifulSoup

from .base import BaseScraper, PriceResult, parse_price
from . import playwright_fallback as pw

logger = logging.getLogger(__name__)

_SELECTORS = [
    "div.priceView-hero-price span[aria-hidden='true']",
    "div.priceView-customer-price span[aria-hidden='true']",
    "[data-automation='product-price'] span[aria-hidden='true']",
    "span.sr-only",
    ".price_FHDfG",
    "[itemprop='price']",
]

_PW_SELECTORS = [
    "div.priceView-hero-price span[aria-hidden='true']",
    "[data-automation='product-price'] span",
    "div.priceView-customer-price span",
    "span.sr-only",
]


class BestBuyScraper(BaseScraper):
    site = "bestbuy"

    def scrape(self, url: str) -> Optional[PriceResult]:
        html = self.get_page(url)

        if html:
            soup = BeautifulSoup(html, "lxml")
            meta = soup.find("meta", {"itemprop": "price"})
            if meta and meta.get("content"):
                price = parse_price(meta["content"])
                if price:
                    return PriceResult(site=self.site, price=price, url=url)

            for selector in _SELECTORS:
                el = soup.select_one(selector)
                if el:
                    text = el.get("content") or el.get_text()
                    text = re.sub(r"[A-Za-z\s]+Price", "", text).strip()
                    price = parse_price(text)
                    if price:
                        logger.debug("bestbuy: $%.2f via '%s'", price, selector)
                        return PriceResult(site=self.site, price=price, url=url)

            logger.warning("bestbuy: no price in HTML — trying Playwright fallback")

        # 403 or no price found — try Playwright (BestBuy requires JS rendering)
        if pw.is_available():
            return pw.scrape_with_playwright(url, self.site, _PW_SELECTORS, wait_ms=3500)

        logger.warning("bestbuy: blocked and Playwright not available: %s", url)
        return None
