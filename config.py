import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
TIMEZONE = os.getenv("TIMEZONE", "Asia/Tashkent")
HEADLESS = os.getenv("HEADLESS", "1") == "1"
# undetected-chromedriver passes bot checks more often than plain Selenium
USE_UC = os.getenv("USE_UC", "0") == "1"
# Optional proxy, e.g. http://gw.provider.com:823 (use IP whitelisting, Chrome cannot take a password here)
PROXY_SERVER = os.getenv("PROXY_SERVER", "").strip()

# Prices older than this are shown with a note in the bot (markets closed, scraper down, etc.)
STALE_AFTER_HOURS = int(os.getenv("STALE_AFTER_HOURS", "6"))

INSTRUMENTS = [
    {
        "code": "ALUMINIUM",
        "name": "Aluminium",
        "url": "https://www.investing.com/commodities/aluminum",
        "currency": "USD",
        "unit": "t",
    },
    {
        "code": "PVC",
        "name": "PVC Futures (DPVc1)",
        "url": "https://www.investing.com/commodities/pvc-com-futures",
        "currency": "CNY",
        "unit": "t",
    },
]
