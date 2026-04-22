"""Playwright fallback with stealth evasion for bot-protected pages.

Install: pip install playwright playwright-stealth && playwright install chromium

Site support:
  amazon.ca   - Works via Playwright + stealth
  bestbuy.ca  - Blocked by Akamai enterprise bot manager (even with stealth)
  walmart.ca  - Blocked by PerimeterX enterprise bot manager (even with stealth)
"""
from __future__ import annotations

import logging
from typing import Optional

from .base import PriceResult, parse_price

logger = logging.getLogger(__name__)

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    _PLAYWRIGHT = True
except ImportError:
    _PLAYWRIGHT = False

try:
    from playwright_stealth import Stealth
    _STEALTH = True
    _stealth = Stealth()
except ImportError:
    _STEALTH = False


def is_available() -> bool:
    return _PLAYWRIGHT


def scrape_with_playwright(
    url: str,
    site: str,
    selectors: list[str],
    wait_ms: int = 3000,
) -> Optional[PriceResult]:
    if not _PLAYWRIGHT:
        logger.debug("playwright not installed; skipping fallback")
        return None

    mode = "stealth" if _STEALTH else "plain"
    logger.info("playwright fallback (%s): trying %s", mode, url)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-CA",
            viewport={"width": 1280, "height": 720},
            extra_http_headers={"Accept-Language": "en-CA,en;q=0.9"},
        )
        page = ctx.new_page()

        # Apply stealth patches to mask headless/automation signals
        if _STEALTH:
            _stealth.apply_stealth_sync(page)

        try:
            page.goto(url, timeout=35_000, wait_until="domcontentloaded")
            page.wait_for_timeout(wait_ms)

            # Bot-page detection
            title = page.title()
            if any(kw in title for kw in ("Access Denied", "Verify Your Identity", "Bot Protection")):
                logger.warning(
                    "playwright (%s): bot protection page '%s' — site requires proxy/API: %s",
                    site, title, url,
                )
                browser.close()
                return None

            for selector in selectors:
                try:
                    # Walk all matches — some selectors (e.g. aok-offscreen)
                    # appear many times; find first with a valid dollar price
                    els = page.query_selector_all(selector)
                    for el in els:
                        text = el.inner_text().strip()
                        if not text or "$" not in text:
                            continue
                        price = parse_price(text)
                        if price:
                            logger.info("playwright: $%.2f via '%s'", price, selector)
                            browser.close()
                            return PriceResult(site=site, price=price, url=url)
                except PWTimeout:
                    continue

        except Exception as exc:
            logger.warning("playwright error for %s: %s", url, exc)
        finally:
            browser.close()

    logger.warning("playwright: no price found for %s", url)
    return None


# Per-site CSS selectors used by each scraper as fallback targets
SITE_SELECTORS: dict[str, list[str]] = {
    "amazon": [
        ".apexPriceToPay span.a-offscreen",
        "span.a-offscreen",
        "#priceblock_ourprice",
        "#corePriceDisplay_desktop_feature_div span.a-offscreen",
    ],
    "bestbuy": [
        "div.priceView-hero-price span[aria-hidden='true']",
        "[data-automation='product-price'] span",
    ],
    "walmart": [
        "[data-testid='price-wrap'] span",
        "[itemprop='price']",
        "span.price-characteristic",
    ],
}
