"""Core tracking logic: fetch -> store -> compare -> alert."""
from __future__ import annotations

import logging
import random
import time
from pathlib import Path
from typing import Optional

from scrapers.amazon import AmazonScraper
from scrapers.bestbuy import BestBuyScraper
from scrapers.walmart import WalmartScraper
from scrapers.base import PriceResult
from core.database import init_db, log_price, get_previous_day_lowest
from core.notifier import send_price_drop_email
from utils.config import load_products, Product

logger = logging.getLogger(__name__)

_SCRAPERS = {
    "amazon": AmazonScraper(),
    "bestbuy": BestBuyScraper(),
    "walmart": WalmartScraper(),
}


def _detect_site(url: str) -> Optional[str]:
    lower = url.lower()
    if "amazon" in lower:
        return "amazon"
    if "bestbuy" in lower:
        return "bestbuy"
    if "walmart" in lower:
        return "walmart"
    return None


def _scrape_url(url: str) -> Optional[PriceResult]:
    site = _detect_site(url)
    if site is None:
        logger.warning("unrecognised site: %s -- skipping", url)
        return None

    scraper = _SCRAPERS.get(site)
    if scraper is None:
        logger.warning("no scraper registered for '%s'", site)
        return None

    # Each scraper handles its own Playwright fallback internally
    return scraper.scrape(url)


def _check_product(product: Product) -> None:
    name = product["name"]
    urls = product.get("urls", [])
    logger.info("-- %s", name)

    results: list[PriceResult] = []
    for i, url in enumerate(urls):
        if i > 0:
            # Polite delay between requests to avoid rate-limiting
            time.sleep(random.uniform(3.0, 6.0))
        try:
            result = _scrape_url(url)
            if result:
                log_price(name, result["site"], result["price"], result["url"])
                results.append(result)
                logger.info("  %-10s $%.2f", result["site"], result["price"])
            else:
                logger.warning("  failed to scrape: %s", url)
        except Exception as exc:
            logger.error("  error scraping %s: %s", url, exc)

    if not results:
        logger.warning("  no prices retrieved for '%s'", name)
        return

    current_low = min(r["price"] for r in results)
    best_result = min(results, key=lambda r: r["price"])
    previous_low = get_previous_day_lowest(name)

    if previous_low is None:
        logger.info("  first record — no comparison yet (current low: $%.2f)", current_low)
        return

    logger.info("  current low: $%.2f  |  previous low: $%.2f", current_low, previous_low)

    if current_low < previous_low:
        logger.info("  PRICE DROP detected!")
        try:
            send_price_drop_email(
                product_name=name,
                old_price=previous_low,
                new_price=current_low,
                url=best_result["url"],
                site=best_result["site"],
            )
        except KeyError as exc:
            logger.error("  email config missing env var: %s", exc)
        except Exception as exc:
            logger.error("  email send failed: %s", exc)
    else:
        logger.info("  no drop (stable or higher)")


def run_tracker(config_path: Path = Path("config/products.json")) -> None:
    init_db()
    products = load_products(config_path)
    logger.info("tracking %d product(s)", len(products))
    for product in products:
        try:
            _check_product(product)
        except Exception as exc:
            logger.error("unhandled error for '%s': %s", product.get("name"), exc)
    logger.info("run complete")
