"""Base scraper: shared session, headers, retry logic, price parsing."""
from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from typing import Optional, TypedDict

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


class PriceResult(TypedDict):
    site: str
    price: float
    url: str


# Windows-compatible User-Agent (avoids Linux UA fingerprinting on some CDNs)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-CA,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Cache-Control": "max-age=0",
}


def make_session(retries: int = 3, backoff: float = 1.5) -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(HEADERS)
    return session


def parse_price(text: str) -> Optional[float]:
    """Extract first valid CAD price from raw text."""
    cleaned = text.replace(",", "").replace("$", "").replace("\xa0", "").strip()
    match = re.search(r"\d{1,5}(?:\.\d{1,2})?", cleaned)
    if match:
        value = float(match.group())
        # Sanity check: prices between $0.01 and $99,999
        if 0.01 <= value <= 99999:
            return value
    return None


class BaseScraper(ABC):
    site: str = ""

    def __init__(self) -> None:
        self.session = make_session()

    @abstractmethod
    def scrape(self, url: str) -> Optional[PriceResult]:
        ...

    def get_page(self, url: str, timeout: int = 20) -> Optional[str]:
        try:
            resp = self.session.get(url, timeout=timeout)
            if resp.status_code == 403:
                logger.warning(
                    "%s: 403 Access Denied (bot protection active — "
                    "install Playwright for JS-rendered fallback): %s",
                    self.site, url,
                )
                return None
            if resp.status_code == 412:
                logger.warning("%s: 412 Precondition Failed (missing required headers): %s", self.site, url)
                return None
            resp.raise_for_status()
            return resp.text
        except requests.Timeout:
            logger.warning("%s: request timed out: %s", self.site, url)
            return None
        except requests.RequestException as exc:
            logger.warning("%s: fetch error (%s): %s", self.site, exc.__class__.__name__, url)
            return None
