# Aluminium & PVC Price Tracker

[English](#english) | [Русский](#русский)

**Telegram bot: [@alu_pvc_prices_bot](https://t.me/alu_pvc_prices_bot)**

| Latest prices in the bot | Excel export |
|---|---|
| <img src="docs/bot.png" width="380"> | <img src="docs/excel.png" width="520"> |

---

## English

### Overview

A Telegram bot that tracks daily prices of two materials from investing.com:

- [Aluminium](https://www.investing.com/commodities/aluminum), USD per tonne
- [PVC Futures (DPVc1)](https://www.investing.com/commodities/pvc-com-futures), CNY per tonne, Dalian Commodity Exchange

Prices are scraped on a schedule, stored with their history in PostgreSQL, and shown in the bot
together with the time of the last fetch. Any user can download the data as an Excel file.

### Task requirements and how they are met

| Requirement | Implementation |
|---|---|
| Parse the two investing.com pages | `scraper.py` uses Selenium to open each page and read the last price, change and change in percent |
| Selenium is allowed | Selenium 4 with headless Chrome, explicit waits, retries, optional undetected-chromedriver |
| User interface: Telegram bot | `bot.py` built with python-telegram-bot: `/price`, `/excel`, inline buttons |
| Show the current price and the last fetch time | Each price in the bot comes with its own "Updated" time in Asia/Tashkent time |
| Deployment | Ubuntu 24.04 VPS on DigitalOcean, the bot runs as a systemd service and restarts automatically |
| Cron jobs | The scraper runs from cron every 2 hours on the same server |
| Download as Excel (important) | `/excel` and the buttons send a formatted `.xlsx` file: Latest, History and one sheet per material |
| Source code on GitHub | This repository |

### How it works

```
cron on VPS (every 2 hours)
      |
  scraper.py  --Selenium + residential proxy-->  investing.com
      |
  PostgreSQL on Neon (prices table, full history)
      |
  bot.py on VPS (systemd)  <--  Telegram users: /price, /excel
```

The scraper and the bot are two separate processes that only share the database.
This keeps the bot fast (it never waits for a page to load) and keeps it working if one scraper run fails:
users still see the last known price with its fetch time.

### Approach

**Scraping.** Selenium opens each page in Chrome and waits for the price element
(`data-test="instrument-price-last"`) instead of using fixed sleeps. Each instrument and each retry gets a fresh
browser, up to three attempts. If a page still cannot be read, a screenshot is saved to `logs/` for debugging.
Images are disabled in Chrome to make pages lighter.

**Storage.** Every successful fetch is inserted as a new row with a UTC timestamp, so the database keeps the full
price history rather than only the latest value. The bot reads the latest row per instrument with
`DISTINCT ON (code)`.

**Scheduling.** cron starts `scraper.py` every 2 hours. Logs go to `logs/scraper.log`.

**Bot.** Commands and inline buttons for the latest prices and Excel downloads. Database calls run in a worker
thread so the bot stays responsive. Errors are logged and the user gets a short message instead of silence.

**Excel export.** Built with pandas and openpyxl: styled header, filters, frozen header row, number and date
formats, column widths, and times converted to local time. `/excel 30` limits the export to the last 30 days.

**Deployment.** A setup script installs Chrome, Python and the dependencies on a fresh server. The bot is a
systemd service, enabled on boot. Secrets live in `.env`, which is not committed.

### Problems solved during development

**Cloudflare blocks data center IPs.** investing.com is behind Cloudflare. From a home connection the scraper
worked right away, but on the VPS every request stopped at the "Just a moment..." check page. I tried:

1. Headless Selenium with a regular user agent and the `webdriver` flag hidden: blocked
2. undetected-chromedriver: blocked
3. A normal (non-headless) Chrome on a virtual display with Xvfb: blocked

Because the same code worked from a residential IP, the block was based on the IP range, not on the browser.
The fix was to route only the scraper's browser through a residential proxy (`PROXY_SERVER`, IP whitelist
authentication). The bot talks to Telegram directly, without the proxy.

**Second page blocked in the same browser session.** Locally, the first page loaded but the second one got the
check page. Opening a fresh browser for every instrument solved it.

### Tech stack

Python 3.12, Selenium, undetected-chromedriver, python-telegram-bot, PostgreSQL (Neon), psycopg 3, pandas,
openpyxl, cron, systemd, Ubuntu 24.04 (DigitalOcean), Decodo residential proxy.

### Project structure

```
.
├── bot.py                Telegram bot
├── scraper.py            Selenium scraper, run by cron
├── db.py                 Database access
├── export.py             Excel report builder
├── config.py             Settings and list of tracked instruments
├── schema.sql            Table definition and useful queries
├── requirements.txt
├── .env.example
├── docs/                 Screenshots
└── deploy/
    ├── setup_server.sh   Installs Chrome, Python venv and dependencies
    ├── price-bot.service systemd unit for the bot
    └── crontab.txt       Scraper schedule
```

### Database

```sql
prices (
    id, code, name, price, change, change_pct,
    currency, unit, source_url, fetched_at TIMESTAMPTZ
)
```

Times are stored in UTC and shown in Asia/Tashkent time in the bot and in the Excel file.
`schema.sql` also has example queries, such as the daily closing price per material.

### Running locally

Requirements: Python 3.11+, Google Chrome, a PostgreSQL database.

```bash
git clone https://github.com/chorieev/metal-price-tracker.git
cd metal-price-tracker
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # fill in BOT_TOKEN and DATABASE_URL

python scraper.py                # fetch prices once
python bot.py                    # start the bot
```

Set `HEADLESS=0` in `.env` to watch the browser while debugging.

### Deployment (Ubuntu VPS)

```bash
git clone https://github.com/chorieev/metal-price-tracker.git /opt/metal-price-tracker
cd /opt/metal-price-tracker
sudo bash deploy/setup_server.sh
sudo nano .env                   # BOT_TOKEN, DATABASE_URL, PROXY_SERVER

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

### Configuration

| Variable | Description |
|---|---|
| `BOT_TOKEN` | Telegram bot token from @BotFather |
| `DATABASE_URL` | PostgreSQL connection string |
| `PROXY_SERVER` | Optional proxy, e.g. `http://gate.example.com:10000` (IP whitelist authentication) |
| `HEADLESS` | `1` to run Chrome without a window |
| `USE_UC` | `1` to use undetected-chromedriver instead of plain Selenium |
| `TIMEZONE` | Time zone used in the bot and the Excel file |
| `STALE_AFTER_HOURS` | Show a note in the bot when the latest data is older than this |

To track another instrument, add it to `INSTRUMENTS` in `config.py`. The bot and the Excel export pick it up
automatically.

### Notes

- **Schedule.** The task asks for daily prices, so every 2 hours is more than enough. Exchanges are closed at night
  and on weekends, and each run goes through a paid proxy, so a higher frequency would mostly fetch the same values.
  The interval is one line in `deploy/crontab.txt`.
- **Weekends and holidays.** The "Updated" time keeps moving, but the prices stay the same until the exchanges reopen.
- **Currencies.** Aluminium is quoted in USD and PVC in CNY, so the two prices should not be compared directly.

### Possible improvements

- Power BI report on top of the same database
- Telegram Mini App with a price chart
- Alerts when a price moves more than a set percentage
- Airflow instead of cron if the number of sources grows
- Docker and automatic deployment with GitHub Actions

---

## Русский

### Описание

Telegram-бот для отслеживания ежедневных цен на два материала с investing.com:

- [Алюминий](https://www.investing.com/commodities/aluminum), USD за тонну
- [Фьючерсы на ПВХ (DPVc1)](https://www.investing.com/commodities/pvc-com-futures), CNY за тонну, Даляньская товарная биржа

Цены собираются по расписанию, сохраняются вместе с историей в PostgreSQL и показываются в боте
вместе со временем последнего обновления. Любой пользователь может скачать данные в Excel.

### Требования задания и их выполнение

| Требование | Реализация |
|---|---|
| Парсинг двух страниц investing.com | `scraper.py` открывает каждую страницу через Selenium и считывает цену, изменение и изменение в процентах |
| Использование Selenium | Selenium 4, Chrome в headless-режиме, явные ожидания, повторные попытки |
| Интерфейс: Telegram-бот | `bot.py` на python-telegram-bot: команды `/price`, `/excel` и кнопки |
| Текущая цена и время последнего обновления | У каждой цены указано время обновления (Asia/Tashkent) |
| Деплой | VPS на DigitalOcean (Ubuntu 24.04), бот работает как systemd-сервис и перезапускается автоматически |
| Cron-задачи | Парсер запускается через cron каждые 2 часа на том же сервере |
| Выгрузка в Excel (важно) | `/excel` и кнопки отправляют оформленный `.xlsx`: последние цены, вся история и лист по каждому материалу |
| Исходный код на GitHub | Этот репозиторий |

### Как это работает

Парсер и бот работают как отдельные процессы и связаны только через базу данных. Бот отвечает мгновенно,
потому что не ждёт загрузки страниц, и продолжает работать, даже если один запуск парсера завершился ошибкой:
пользователь видит последнюю известную цену и время её получения.

### Какие проблемы были решены

**Cloudflare блокирует IP дата-центров.** С домашнего интернета парсер работал сразу, но с сервера все запросы
останавливались на проверке "Just a moment...". Обычный headless Selenium, undetected-chromedriver и Chrome
в обычном режиме на виртуальном дисплее (Xvfb) были заблокированы. Так как тот же код работал с домашнего IP,
блокировка зависела от диапазона IP, а не от браузера. Решение: трафик браузера парсера идёт через
резидентный прокси (`PROXY_SERVER`), а бот обращается к Telegram напрямую.

**Блокировка второй страницы в одной сессии.** Решено запуском нового браузера для каждого инструмента.

### Технологии

Python 3.12, Selenium, python-telegram-bot, PostgreSQL (Neon), psycopg 3, pandas, openpyxl, cron, systemd,
Ubuntu 24.04 (DigitalOcean), резидентный прокси Decodo.

Инструкции по запуску и деплою приведены в английской части выше.
