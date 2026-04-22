#!/usr/bin/env python3
"""Price Log System — entry point.

First time:  python setup.py
Then:
    python main.py                                   # interactive menu
    python main.py --run-now                         # immediate check then exit
    python main.py --add-url "NAME" "https://..."   # add URL then exit
    python main.py --scheduler --time 09:30          # background daily scheduler
    python main.py --verbose                         # debug logging
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import schedule
from dotenv import load_dotenv

from utils.logger import setup_logging
from utils.config import add_url
from core.tracker import run_tracker

ENV_PATH = Path(".env")
CONFIG_PATH_DEFAULT = Path("config/products.json")


def _check_setup(config_path: Path) -> None:
    """Redirect to setup.py if first run (no .env or no products)."""
    from rich.console import Console
    from rich.panel import Panel
    console = Console()

    missing = []
    if not ENV_PATH.exists():
        missing.append(".env (email credentials)")
    if not config_path.exists() or config_path.stat().st_size < 10:
        missing.append("config/products.json (products to track)")

    if missing:
        console.print()
        console.print(Panel(
            "[bold yellow]Setup required[/bold yellow]\n\n"
            "Missing: " + ", ".join(missing) + "\n\n"
            "Run setup first:\n"
            "  [bold cyan]python setup.py[/bold cyan]",
            expand=False,
        ))
        sys.exit(0)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Track product prices on Amazon.ca and get email alerts on drops.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="Check prices immediately then exit",
    )
    parser.add_argument(
        "--add-url",
        nargs=2,
        metavar=("PRODUCT_NAME", "URL"),
        help='Add URL to a product (creates product if new). '
             'Example: --add-url "Sony XM5" "https://www.amazon.ca/dp/B09XS7JWHH"',
    )
    parser.add_argument(
        "--config",
        default=str(CONFIG_PATH_DEFAULT),
        metavar="PATH",
        help="Path to products.json",
    )
    parser.add_argument(
        "--time",
        default="08:00",
        metavar="HH:MM",
        help="Daily run time for --scheduler mode",
    )
    parser.add_argument(
        "--scheduler",
        action="store_true",
        help="Run as a background daily scheduler (no interactive menu)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable DEBUG logging",
    )
    return parser.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()

    level = logging.DEBUG if args.verbose else logging.INFO
    setup_logging(level)
    logger = logging.getLogger(__name__)

    config_path = Path(args.config)

    # ── add-url: no setup check needed ──────────────────────────────────────
    if args.add_url:
        product_name, url = args.add_url
        msg = add_url(product_name, url, config_path)
        print(msg)
        return

    # ── all other modes require setup ────────────────────────────────────────
    _check_setup(config_path)

    # ── immediate check ──────────────────────────────────────────────────────
    if args.run_now:
        logger.info("running tracker now (--run-now)")
        run_tracker(config_path)
        return

    # ── background scheduler ─────────────────────────────────────────────────
    if args.scheduler:
        logger.info("scheduler active — daily run at %s", args.time)
        run_tracker(config_path)
        schedule.every().day.at(args.time).do(run_tracker, config_path=config_path)
        while True:
            schedule.run_pending()
            time.sleep(60)
        return

    # ── default: interactive menu ────────────────────────────────────────────
    from utils.menu import run_menu
    run_menu(config_path)


if __name__ == "__main__":
    main()
