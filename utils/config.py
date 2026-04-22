"""Load, validate, and mutate products.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TypedDict

DEFAULT_CONFIG = Path("config/products.json")


class Product(TypedDict, total=False):
    name: str
    urls: list[str]
    keywords: list[str]


def load_raw(path: Path) -> list[Product]:
    """Load all products, including those with no URLs (used by the menu)."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def load_products(path: Path) -> list[Product]:
    """Load and validate products; skip entries with no URLs."""
    if not path.exists():
        print(f"ERROR: config not found: {path}", file=sys.stderr)
        sys.exit(1)
    data = load_raw(path)
    if not isinstance(data, list):
        print("ERROR: products.json must be a JSON array", file=sys.stderr)
        sys.exit(1)
    valid = []
    for item in data:
        if not item.get("name"):
            continue
        if not item.get("urls"):
            print(f"WARNING: '{item.get('name')}' has no URLs — skipping")
            continue
        valid.append(item)
    return valid


def save_products(products: list[Product], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)
        f.write("\n")


def add_url(product_name: str, url: str, path: Path) -> str:
    """Add URL to an existing product or create a new one. Returns status message."""
    products = load_raw(path)

    for p in products:
        if p.get("name", "").lower() == product_name.lower():
            urls: list[str] = p.setdefault("urls", [])
            if url in urls:
                return f"URL already tracked under '{p['name']}'"
            urls.append(url)
            save_products(products, path)
            return f"Added URL to existing product '{p['name']}'"

    # Product not found — create it
    products.append({"name": product_name, "urls": [url]})
    save_products(products, path)
    return f"Created new product '{product_name}' with URL"


def remove_url(product_name: str, url: str, path: Path) -> str:
    products = load_raw(path)
    for p in products:
        if p.get("name", "").lower() == product_name.lower():
            urls = p.get("urls", [])
            if url not in urls:
                return "URL not found in that product"
            urls.remove(url)
            save_products(products, path)
            return f"Removed URL from '{p['name']}'"
    return f"Product '{product_name}' not found"


def remove_product(product_name: str, path: Path) -> str:
    products = load_raw(path)
    before = len(products)
    products = [p for p in products if p.get("name", "").lower() != product_name.lower()]
    if len(products) == before:
        return f"Product '{product_name}' not found"
    save_products(products, path)
    return f"Removed product '{product_name}'"
