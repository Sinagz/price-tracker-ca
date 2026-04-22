#!/usr/bin/env python3
"""First-time setup wizard.

Run once:  python setup.py
Then:      python main.py            (interactive menu / scheduler)
"""
from __future__ import annotations

import io
import json
import re
import smtplib
import sys
from pathlib import Path

from dotenv import set_key
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich import box

# Force UTF-8 on Windows so box-drawing chars don't crash cp1252
_utf8_out = io.TextIOWrapper(
    sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True
)
C = Console(file=_utf8_out, highlight=False)

# Prompt/Confirm wired to our UTF-8 console
def ask(prompt: str, *, default: str = "", password: bool = False) -> str:
    return Prompt.ask(prompt, console=C, default=default, password=password)

def confirm(prompt: str, *, default: bool = False) -> bool:
    return Confirm.ask(prompt, console=C, default=default)


ENV_PATH   = Path(".env")
CONFIG_PATH = Path("config/products.json")


# ── UI helpers ────────────────────────────────────────────────────────────────

def _header() -> None:
    C.print()
    C.print(Panel(
        "[bold cyan]Price Log System[/bold cyan]  —  Setup\n"
        "[dim]Takes about 2 minutes. Run once, then forget it.[/dim]",
        box=box.DOUBLE_EDGE, expand=False,
    ))
    C.print()

def _section(n: int, total: int, title: str) -> None:
    C.print(f"\n[bold yellow]-- Step {n}/{total}: {title} --[/bold yellow]\n")

def _ok(msg: str)   -> None: C.print(f"  [green]OK[/green]  {msg}")
def _warn(msg: str) -> None: C.print(f"  [yellow]![/yellow]  {msg}")
def _err(msg: str)  -> None: C.print(f"  [red]ERR[/red] {msg}")

def _is_amazon_ca(url: str) -> bool:
    return bool(re.search(r"amazon\.ca/.+/dp/[A-Z0-9]{10}", url)
                or re.search(r"amazon\.ca/dp/[A-Z0-9]{10}", url))


# ── steps ─────────────────────────────────────────────────────────────────────

def step_email() -> tuple[str, str, str]:
    """Returns (smtp_host, smtp_user, smtp_pass)."""
    _section(1, 4, "Email Notifications")

    C.print(
        "  Price drop alerts are sent via [bold]Gmail[/bold].\n"
        "  You need a Gmail App Password (not your regular password).\n\n"
        "  How to get an App Password:\n"
        "    1. Visit  https://myaccount.google.com/apppasswords\n"
        "    2. Sign in  ->  name it anything  ->  click Create\n"
        "    3. Copy the 16-character password shown\n"
    )

    while True:
        email = ask("  Your Gmail address").strip()
        if "@" not in email or "." not in email:
            _err("Not a valid email — try again")
            continue
        break

    while True:
        app_pw = ask(
            "  Gmail App Password (spaces are OK)", password=True
        ).strip().replace(" ", "")
        if len(app_pw) < 16:
            _err(f"Too short ({len(app_pw)} chars) — should be 16 — try again")
            continue
        break

    C.print()
    C.print("  [dim]Testing Gmail connection...[/dim]")

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=12) as s:
            s.ehlo()
            s.starttls()
            s.login(email, app_pw)
        _ok("Gmail connection successful!")
        return "smtp.gmail.com", email, app_pw

    except smtplib.SMTPAuthenticationError:
        _err("Authentication failed.")
        C.print(
            "\n  Common causes:\n"
            "  - Used regular password instead of App Password\n"
            "  - 2-Step Verification not enabled on Google account\n"
            "  - App Password was copied incorrectly\n"
        )
        if confirm("  Retry email setup?", default=True):
            return step_email()
        _warn("Skipping email — alerts will be logged but not sent.")
        return "", email, ""

    except Exception as exc:
        _err(f"Connection error: {exc}")
        if confirm("  Retry?", default=True):
            return step_email()
        return "", email, ""


def step_notify(sender: str) -> str:
    _section(2, 4, "Notification Recipient")
    C.print(f"  Alerts will be sent to: [bold]{sender}[/bold]")
    if confirm("  Send to a different email address?", default=False):
        return ask("  Recipient email").strip()
    return sender


def step_products() -> list[dict]:
    _section(3, 4, "Products to Track")
    C.print(
        "  Add the Amazon.ca URL for each product you want to monitor.\n"
        "  Example: https://www.amazon.ca/dp/B09XS7JWHH\n\n"
        "  Tip: you can add more later with:\n"
        '    python main.py --add-url "Product Name" "https://..."\n'
    )

    products: list[dict] = []

    while True:
        idx = len(products) + 1
        C.print(f"  [dim]--- Product #{idx} ---[/dim]")

        while True:
            name = ask("  Product name (e.g. Sony WH-1000XM5)").strip()
            if name:
                break
            _err("Name cannot be empty")

        urls: list[str] = []
        while True:
            url = ask("  Amazon.ca URL").strip()
            if not url:
                if not urls:
                    _warn("Need at least one URL — try again")
                    continue
                break
            if not _is_amazon_ca(url):
                _warn(
                    "URL doesn't look like an Amazon.ca product page.\n"
                    "  Expected: https://www.amazon.ca/dp/XXXXXXXXXX"
                )
                if not confirm("  Add it anyway?", default=False):
                    continue
            if url in urls:
                _warn("Already added that URL")
                continue
            urls.append(url)
            _ok(f"URL added")
            if not confirm("  Add another URL for this same product?", default=False):
                break

        products.append({"name": name, "urls": urls})
        _ok(f"'{name}' saved ({len(urls)} URL)")
        C.print()

        if not confirm("  Track another product?", default=False):
            break

    return products


def step_schedule() -> str:
    _section(4, 4, "Daily Check Schedule")
    C.print(
        "  The tracker runs once per day at the time you choose.\n"
        "  It emails you [bold]only when a price drops[/bold].\n"
    )
    while True:
        t = ask("  Daily check time (24h, e.g. 08:00)", default="08:00").strip()
        if re.match(r"^([01]\d|2[0-3]):[0-5]\d$", t):
            return t
        _err("Format must be HH:MM — e.g. 08:00 or 20:30")


# ── persist & run ─────────────────────────────────────────────────────────────

def save_env(host: str, user: str, pw: str, notify: str) -> None:
    ENV_PATH.touch(exist_ok=True)
    for key, val in [
        ("SMTP_HOST", host),
        ("SMTP_PORT", "587"),
        ("SMTP_USER", user),
        ("SMTP_PASS", pw),
        ("NOTIFY_EMAIL", notify),
    ]:
        set_key(str(ENV_PATH), key, val)


def save_products(products: list[dict]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing: list[dict] = []
    if CONFIG_PATH.exists():
        try:
            existing = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass

    seen = {p["name"].lower() for p in existing}
    for p in products:
        if p["name"].lower() not in seen:
            existing.append(p)

    CONFIG_PATH.write_text(
        json.dumps(existing, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    _header()

    smtp_host, smtp_user, smtp_pass = step_email()
    notify_email   = step_notify(smtp_user)
    products       = step_products()
    run_time       = step_schedule()

    if not products:
        _err("No products added — re-run setup.py to try again.")
        sys.exit(1)

    C.print()
    save_env(smtp_host, smtp_user, smtp_pass, notify_email)
    save_products(products)
    _ok(".env written")
    _ok("config/products.json written")

    C.print()
    C.print(Panel(
        "[bold green]Setup complete![/bold green]\n\n"
        f"  Products tracked : [bold]{len(products)}[/bold]\n"
        f"  Alerts sent to   : [bold]{notify_email}[/bold]\n"
        f"  Daily check at   : [bold]{run_time}[/bold]\n\n"
        "[dim]What to run next:[/dim]\n"
        "  python main.py                    - open interactive menu\n"
        "  python main.py --run-now          - check prices right now\n"
        f"  python main.py --scheduler --time {run_time}  - start daily scheduler",
        box=box.ROUNDED, expand=False,
    ))

    C.print()
    if confirm("  Run a price check right now?", default=True):
        C.print()
        from dotenv import load_dotenv
        load_dotenv()
        from utils.logger import setup_logging
        import logging
        setup_logging(logging.INFO)
        from core.tracker import run_tracker
        run_tracker(CONFIG_PATH)

    C.print()
    C.print(
        f"[dim]Start the daily scheduler with:[/dim]\n"
        f"  [cyan]python main.py --scheduler --time {run_time}[/cyan]\n"
    )


if __name__ == "__main__":
    main()
