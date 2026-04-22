# Price Log System

Track product prices across Canadian e-commerce sites (Amazon.ca, BestBuy.ca, Walmart.ca). Logs price history to SQLite and sends email alerts when a price drops below its previous day's low.

## Features

- Scrapes Amazon.ca, BestBuy.ca, Walmart.ca via `requests` + `BeautifulSoup`
- Optional Playwright fallback for JS-rendered pages
- SQLite price history with per-product daily logging
- Email alerts (HTML + plain text) sent **only on price drops**
- Daily scheduler with a single-run CLI flag
- Rotating log files

---

## Project Structure

```
price_log_system/
├── main.py                  # Entry point & scheduler
├── config/
│   └── products.json        # Products to track
├── scrapers/
│   ├── base.py              # Shared session, retry, price parsing
│   ├── amazon.py
│   ├── bestbuy.py
│   ├── walmart.py
│   └── playwright_fallback.py
├── core/
│   ├── database.py          # SQLite operations
│   ├── notifier.py          # SMTP email
│   └── tracker.py           # Orchestration logic
├── utils/
│   ├── config.py            # products.json loader
│   └── logger.py            # Rotating log setup
├── data/                    # Created at runtime (prices.db)
├── logs/                    # Created at runtime (price_tracker.log)
├── .env.example
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Clone & create virtual environment

```bash
git clone https://github.com/youruser/price_log_system.git
cd price_log_system

python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

#### Optional: Playwright (JS-heavy page fallback)

```bash
pip install playwright
playwright install chromium
```

### 3. Configure email credentials

```bash
cp .env.example .env
```

Edit `.env`:

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASS=your_app_password   # Gmail: generate at myaccount.google.com/apppasswords
NOTIFY_EMAIL=you@gmail.com
```

> **Gmail users**: Enable 2-Step Verification, then create an [App Password](https://myaccount.google.com/apppasswords). Use the generated 16-character password as `SMTP_PASS`.

### 4. Add products to track

Edit `config/products.json`:

```json
[
  {
    "name": "Sony WH-1000XM5 Headphones",
    "urls": [
      "https://www.amazon.ca/dp/B09XS7JWHH",
      "https://www.bestbuy.ca/en-ca/product/.../15635433"
    ]
  }
]
```

Each product needs a `name` and at least one URL. Supported domains: `amazon.ca`, `bestbuy.ca`, `walmart.ca`.

---

## Usage

### Run once immediately

```bash
python main.py --run-now
```

### Start daily scheduler (runs at 08:00 by default)

```bash
python main.py
```

### Custom schedule time

```bash
python main.py --time 09:30
```

### Debug / verbose output

```bash
python main.py --run-now --verbose
```

### All options

```
usage: main.py [-h] [--run-now] [--config PATH] [--time HH:MM] [--verbose]

options:
  --run-now          Run immediately then exit
  --config PATH      Path to products.json  [default: config/products.json]
  --time HH:MM       Daily run time         [default: 08:00]
  --verbose, -v      Enable DEBUG logging
```

---

## Running as a Linux service (systemd)

```ini
# /etc/systemd/system/price-tracker.service
[Unit]
Description=Price Log System
After=network.target

[Service]
Type=simple
WorkingDirectory=/home/youruser/price_log_system
ExecStart=/home/youruser/price_log_system/.venv/bin/python main.py
Restart=on-failure
EnvironmentFile=/home/youruser/price_log_system/.env

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable price-tracker
sudo systemctl start price-tracker
sudo journalctl -u price-tracker -f
```

---

## Running with cron (alternative)

```bash
# Run daily at 8 AM
0 8 * * * cd /home/youruser/price_log_system && .venv/bin/python main.py --run-now >> logs/cron.log 2>&1
```

---

## How price comparison works

1. Each run scrapes all URLs for a product and logs prices to SQLite.
2. The tracker fetches the **minimum price from the most recent previous day**.
3. If today's lowest price is **strictly less than** the previous day's lowest → email alert sent.
4. First-run products (no history) are recorded but not alerted.

---

## Extending with a new site

1. Create `scrapers/mynewsite.py` extending `BaseScraper`
2. Set `site = "mynewsite"`
3. Implement `scrape(url) -> Optional[PriceResult]`
4. Register it in `core/tracker.py`'s `_SCRAPERS` dict and `_detect_site()`

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `KeyError: 'SMTP_HOST'` | `.env` not loaded — run from project root or check `.env` exists |
| Amazon returns `None` | CAPTCHA triggered — add delays, rotate User-Agent, or use Playwright |
| BestBuy returns `None` | Site may have updated CSS classes — inspect page and update selectors in `scrapers/bestbuy.py` |
| Walmart returns `None` | Check if `__NEXT_DATA__` JSON structure changed — update `_extract_from_next_data()` |
| No alert on first run | Expected — first run only records prices, comparison needs ≥2 days of data |

---

## License

MIT
