# Aluminium & PVC Price Tracker

Telegram bot that tracks daily prices of two materials from investing.com:

- [Aluminium](https://www.investing.com/commodities/aluminum) (USD per tonne)
- [PVC Futures, DPVc1](https://www.investing.com/commodities/pvc-com-futures) (CNY per tonne, Dalian exchange)

Bot: **[@YOUR_BOT_USERNAME](https://t.me/YOUR_BOT_USERNAME)**

<!-- Add screenshots of the bot here: docs/price.png, docs/excel.png -->

## Features

- Scheduled scraping with Selenium (every 30 minutes via cron)
- Price history stored in PostgreSQL, so every fetch is kept, not only the latest value
- `/price` shows the current price, change, and last fetch time for each material
- `/excel` sends a formatted Excel file: latest prices, full history, and one sheet per material
- `/excel 30` exports only the last 30 days
- Retries, logging, and a debug screenshot when a page cannot be parsed
- A note in the bot when data is old (weekends and exchange holidays)

## How it works

```
cron (every 30 min)
      |
  scraper.py  --Selenium-->  investing.com
      |
  PostgreSQL (prices table)
      |
   bot.py  <--  Telegram users: /price, /excel
```

The scraper and the bot are separate processes and only share the database.
If the scraper fails for one run, the bot keeps working and shows the last known price with its timestamp.

## Stack

Python 3.11, Selenium, python-telegram-bot, PostgreSQL (Neon), psycopg 3, pandas, openpyxl, cron, systemd, Ubuntu VPS.

## Project structure

```
.
├── bot.py               Telegram bot
├── scraper.py           Selenium scraper, run by cron
├── db.py                Database access
├── export.py            Excel report builder
├── config.py            Settings and list of tracked instruments
├── schema.sql           Table definition and useful queries
├── requirements.txt
├── .env.example
└── deploy/
    ├── setup_server.sh  Installs Chrome, Python venv, dependencies
    ├── price-bot.service systemd unit for the bot
    └── crontab.txt      Schedule for the scraper
```

## Database

```sql
prices (
    id, code, name, price, change, change_pct,
    currency, unit, source_url, fetched_at TIMESTAMPTZ
)
```

Times are stored in UTC and shown in Asia/Tashkent time in the bot and in the Excel file.

## Running locally

Requirements: Python 3.11+, Google Chrome, a PostgreSQL database.

```bash
git clone https://github.com/YOUR_USERNAME/metal-price-tracker.git
cd metal-price-tracker
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then fill in BOT_TOKEN and DATABASE_URL

python scraper.py                # fetch prices once
python bot.py                    # start the bot
```

Set `HEADLESS=0` in `.env` to watch the browser while debugging.

## Deployment (Ubuntu VPS)

```bash
sudo git clone https://github.com/YOUR_USERNAME/metal-price-tracker.git /opt/metal-price-tracker
cd /opt/metal-price-tracker
sudo bash deploy/setup_server.sh
sudo nano .env                   # fill in BOT_TOKEN and DATABASE_URL

.venv/bin/python scraper.py      # check that scraping works on the server

sudo cp deploy/price-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now price-bot

crontab -e                       # paste the lines from deploy/crontab.txt
```

Useful commands:

```bash
sudo systemctl status price-bot
sudo journalctl -u price-bot -f
tail -f logs/scraper.log
```

## Adding another instrument

Add an entry to `INSTRUMENTS` in `config.py`. Both the bot and the Excel export pick it up automatically.

## Notes and limitations

- investing.com is protected by Cloudflare and may block automated browsers, especially from data center IPs. The scraper uses a regular user agent, hides the `webdriver` flag, waits explicitly for the price element and retries up to three times. If a page still cannot be read, a screenshot is saved to `logs/` for debugging.
- Aluminium and PVC are quoted in different currencies (USD and CNY), so their prices should not be compared directly.
- Prices do not change on weekends and exchange holidays. The bot shows a note when the latest data is older than 6 hours.

## Possible improvements

- Power BI report on top of the same database
- Telegram Mini App with a price chart
- Alerts when a price moves more than a set percentage
- Airflow instead of cron if the number of sources grows
- Docker and automatic deployment with GitHub Actions
