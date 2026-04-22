"""Amazon.ca scraper — requests/BS4 with automatic Playwright fallback."""
from __future__ import annotations

import logging
from typing import Optional

from bs4 import BeautifulSoup

from .base import BaseScraper, PriceResult, parse_price
from . import playwright_fallback as pw

logger = logging.getLogger(__name__)

_SELECTORS = [
    ".apexPriceToPay span.a-offscreen",          # standard buy box
    ".reinventPricePriceToPay span.aok-offscreen", # new reinvent layout
    "span.a-offscreen",                            # generic accessible price
    "span.aok-offscreen",                          # newer layout variant
    "#priceblock_ourprice",
    "#priceblock_dealprice",
    "#priceblock_saleprice",
    "span.a-color-price",
    "#price_inside_buybox",
    "#newBuyBoxPrice",
    "#corePriceDisplay_desktop_feature_div span.a-offscreen",
]

_PW_SELECTORS = [
    ".apexPriceToPay span.a-offscreen",
    ".reinventPricePriceToPay span.aok-offscreen",
    "span.a-offscreen",
    "span.aok-offscreen",
    "#priceblock_ourprice",
    "#corePriceDisplay_desktop_feature_div span.a-offscreen",
]


class AmazonScraper(BaseScraper):
    site = "amazon"

    def scrape(self, url: str) -> Optional[PriceResult]:
        html = self.get_page(url)

        if html:
            soup = BeautifulSoup(html, "lxml")
            captcha = soup.find("form", {"action": "/errors/validateCaptcha"})
            if not captcha:
                for selector in _SELECTORS:
                    el = soup.select_one(selector)
                    if el:
                        price = parse_price(el.get_text())
                        if price:
                            logger.debug("amazon: $%.2f via '%s'", price, selector)
                            return PriceResult(site=self.site, price=price, url=url)
                logger.warning("amazon: no price found at %s", url)
                return None
            else:
                logger.warning("amazon: CAPTCHA hit — trying Playwright fallback")

        # CAPTCHA or fetch failed — try Playwright
        if pw.is_available():
            return pw.scrape_with_playwright(url, self.site, _PW_SELECTORS, wait_ms=3000)

        logger.warning("amazon: failed and Playwright not available: %s", url)
        return None
