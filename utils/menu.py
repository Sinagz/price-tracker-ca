"""Interactive menu for non-technical users."""
from __future__ import annotations

import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich import box
from rich.text import Text

from utils.config import load_raw, add_url, remove_url, remove_product, save_products
from core.database import init_db, get_price_history
from core.tracker import run_tracker

console = Console()


# ── helpers ───────────────────────────────────────────────────────────────────

def _header() -> None:
    console.print(Panel(
        "[bold cyan]Price Log System[/bold cyan]\n"
        "[dim]Track prices on Amazon.ca · BestBuy.ca · Walmart.ca[/dim]",
        box=box.DOUBLE_EDGE,
        expand=False,
    ))


def _pause() -> None:
    console.print()
    Prompt.ask("[dim]Press Enter to continue[/dim]", default="")


def _detect_site(url: str) -> str:
    lower = url.lower()
    if "amazon" in lower:
        return "amazon.ca"
    if "bestbuy" in lower:
        return "bestbuy.ca"
    if "walmart" in lower:
        return "walmart.ca"
    return "unknown site"


# ── screens ───────────────────────────────────────────────────────────────────

def screen_list_products(config_path: Path) -> None:
    console.clear()
    _header()
    products = load_raw(config_path)

    if not products:
        console.print("\n[yellow]No products tracked yet.[/yellow]")
        console.print("Use [bold]Add a product[/bold] to get started.\n")
        _pause()
        return

    for i, p in enumerate(products, 1):
        console.print(f"\n[bold]{i}. {p.get('name', '(unnamed)')}[/bold]")
        urls = p.get("urls", [])
        if urls:
            for url in urls:
                site = _detect_site(url)
                console.print(f"   [dim]•[/dim] [{site}]  {url}")
        else:
            console.print("   [dim italic]No URLs added yet[/dim italic]")

    _pause()


def screen_add_url(config_path: Path) -> None:
    console.clear()
    _header()
    console.print("\n[bold]Add a URL to track[/bold]\n")
    console.print(
        "[dim]Paste the full product page URL from Amazon.ca, BestBuy.ca, or Walmart.ca.[/dim]\n"
    )

    url = Prompt.ask("  Product URL").strip()
    if not url:
        console.print("[red]No URL entered — cancelled.[/red]")
        _pause()
        return

    site = _detect_site(url)
    if site == "unknown site":
        console.print(
            "[yellow]Warning:[/yellow] URL doesn't look like a supported site. "
            "It will still be saved but may not scrape correctly."
        )

    console.print(f"\n  [dim]Detected:[/dim] {site}")
    console.print()

    # Show existing products to pick from
    products = load_raw(config_path)
    if products:
        console.print("[bold]Which product does this URL belong to?[/bold]\n")
        for i, p in enumerate(products, 1):
            console.print(f"  [cyan]{i}.[/cyan] {p.get('name', '(unnamed)')}")
        console.print(f"  [cyan]{len(products) + 1}.[/cyan] [italic]Create a new product[/italic]")
        console.print()

        choice_str = Prompt.ask(
            "  Enter number",
            default=str(len(products) + 1),
        )
        try:
            choice = int(choice_str)
        except ValueError:
            console.print("[red]Invalid input — cancelled.[/red]")
            _pause()
            return

        if 1 <= choice <= len(products):
            product_name = products[choice - 1]["name"]
        else:
            product_name = Prompt.ask("  New product name").strip()
            if not product_name:
                console.print("[red]No name entered — cancelled.[/red]")
                _pause()
                return
    else:
        product_name = Prompt.ask("  Product name").strip()
        if not product_name:
            console.print("[red]No name entered — cancelled.[/red]")
            _pause()
            return

    msg = add_url(product_name, url, config_path)
    console.print(f"\n[green]✓[/green] {msg}")
    _pause()


def screen_remove_url(config_path: Path) -> None:
    console.clear()
    _header()
    console.print("\n[bold]Remove a URL[/bold]\n")

    products = load_raw(config_path)
    all_urls: list[tuple[str, str]] = []  # (product_name, url)
    for p in products:
        for url in p.get("urls", []):
            all_urls.append((p["name"], url))

    if not all_urls:
        console.print("[yellow]No URLs tracked yet.[/yellow]")
        _pause()
        return

    for i, (name, url) in enumerate(all_urls, 1):
        console.print(f"  [cyan]{i}.[/cyan] [{name}]  {url}")

    console.print()
    choice_str = Prompt.ask("  Enter number to remove (or Enter to cancel)", default="")
    if not choice_str:
        return

    try:
        idx = int(choice_str) - 1
        if not (0 <= idx < len(all_urls)):
            raise ValueError
    except ValueError:
        console.print("[red]Invalid choice — cancelled.[/red]")
        _pause()
        return

    name, url = all_urls[idx]
    if Confirm.ask(f"\n  Remove [bold]{url}[/bold] from '{name}'?"):
        msg = remove_url(name, url, config_path)
        console.print(f"\n[green]✓[/green] {msg}")
    else:
        console.print("[dim]Cancelled.[/dim]")
    _pause()


def screen_remove_product(config_path: Path) -> None:
    console.clear()
    _header()
    console.print("\n[bold]Remove a product[/bold]\n")

    products = load_raw(config_path)
    if not products:
        console.print("[yellow]No products tracked yet.[/yellow]")
        _pause()
        return

    for i, p in enumerate(products, 1):
        url_count = len(p.get("urls", []))
        console.print(f"  [cyan]{i}.[/cyan] {p['name']}  [dim]({url_count} URL{'s' if url_count != 1 else ''})[/dim]")

    console.print()
    choice_str = Prompt.ask("  Enter number to remove (or Enter to cancel)", default="")
    if not choice_str:
        return

    try:
        idx = int(choice_str) - 1
        if not (0 <= idx < len(products)):
            raise ValueError
    except ValueError:
        console.print("[red]Invalid choice — cancelled.[/red]")
        _pause()
        return

    name = products[idx]["name"]
    if Confirm.ask(
        f"\n  [red]Remove '{name}' and all its URLs?[/red] This cannot be undone."
    ):
        msg = remove_product(name, config_path)
        console.print(f"\n[green]✓[/green] {msg}")
    else:
        console.print("[dim]Cancelled.[/dim]")
    _pause()


def screen_price_history(config_path: Path) -> None:
    console.clear()
    _header()
    console.print("\n[bold]Price history[/bold]\n")

    init_db()
    products = load_raw(config_path)
    if not products:
        console.print("[yellow]No products tracked yet.[/yellow]")
        _pause()
        return

    for i, p in enumerate(products, 1):
        console.print(f"  [cyan]{i}.[/cyan] {p['name']}")

    console.print()
    choice_str = Prompt.ask("  Pick a product number", default="1")
    try:
        idx = int(choice_str) - 1
        if not (0 <= idx < len(products)):
            raise ValueError
    except ValueError:
        console.print("[red]Invalid choice.[/red]")
        _pause()
        return

    name = products[idx]["name"]
    history = get_price_history(name, limit=30)

    if not history:
        console.print(f"\n[yellow]No price data yet for '{name}'.[/yellow]")
        console.print("[dim]Run a check first to collect prices.[/dim]")
        _pause()
        return

    table = Table(
        title=f"Price History — {name}",
        box=box.SIMPLE_HEAVY,
        show_lines=True,
    )
    table.add_column("Date", style="dim", width=12)
    table.add_column("Site", width=12)
    table.add_column("Price", justify="right", style="bold")

    prev_price: float | None = None
    for row in history:
        price = row["price"]
        date = row["date"]
        site = row["site"].title()

        if prev_price is None:
            price_str = f"[white]${price:.2f}[/white]"
        elif price < prev_price:
            price_str = f"[green]${price:.2f}  ↓[/green]"
        elif price > prev_price:
            price_str = f"[red]${price:.2f}  ↑[/red]"
        else:
            price_str = f"[dim]${price:.2f}[/dim]"

        table.add_row(date, site, price_str)
        prev_price = price

    console.print()
    console.print(table)
    _pause()


def screen_run_now(config_path: Path) -> None:
    console.clear()
    _header()
    console.print("\n[bold]Running price check now…[/bold]\n")
    console.print("[dim]This may take a minute depending on how many products you track.[/dim]\n")
    try:
        run_tracker(config_path)
        console.print("\n[green]✓ Check complete![/green]")
    except Exception as exc:
        console.print(f"\n[red]Error during check:[/red] {exc}")
    _pause()


# ── main loop ─────────────────────────────────────────────────────────────────

MENU_ITEMS = [
    ("View tracked products",            screen_list_products),
    ("Add a URL to track",               screen_add_url),
    ("Remove a URL",                     screen_remove_url),
    ("Remove a product",                 screen_remove_product),
    ("View price history",               screen_price_history),
    ("Run price check now",              screen_run_now),
]


def run_menu(config_path: Path) -> None:
    while True:
        console.clear()
        _header()

        console.print()
        for i, (label, _) in enumerate(MENU_ITEMS, 1):
            console.print(f"  [cyan]{i}.[/cyan]  {label}")
        console.print(f"\n  [cyan]q.[/cyan]  Quit")
        console.print()

        choice = Prompt.ask("  What would you like to do?", default="").strip().lower()

        if choice == "q":
            console.print("\n[dim]Goodbye![/dim]\n")
            sys.exit(0)

        try:
            idx = int(choice) - 1
            if not (0 <= idx < len(MENU_ITEMS)):
                raise ValueError
        except ValueError:
            console.print("[red]Invalid choice — please enter a number from the list.[/red]")
            _pause()
            continue

        _, fn = MENU_ITEMS[idx]
        fn(config_path)
