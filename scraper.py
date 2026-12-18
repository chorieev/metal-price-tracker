import logging
import os
import random
import sys
import time
from datetime import datetime

# Stop selenium-manager from sending usage stats on every run
os.environ.setdefault("SE_AVOID_STATS", "true")

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config import HEADLESS, INSTRUMENTS, PROXY_SERVER, USE_UC
from db import init_db, save_price

PRICE_SELECTOR = '[data-test="instrument-price-last"]'
CHANGE_SELECTOR = '[data-test="instrument-price-change"]'
CHANGE_PCT_SELECTOR = '[data-test="instrument-price-change-percent"]'

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

MAX_ATTEMPTS = 3
CHALLENGE_TIMEOUT = 45
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("scraper")


def common_arguments():
    args = [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu",
        "--window-size=1366,900",
        "--lang=en-US",
        # Images are not needed for the price and make up most of the page weight
        "--blink-settings=imagesEnabled=false",
    ]
    if PROXY_SERVER:
        args.append(f"--proxy-server={PROXY_SERVER}")
    return args


def build_uc_driver():
    import undetected_chromedriver as uc

    options = uc.ChromeOptions()
    for arg in common_arguments():
        options.add_argument(arg)
    options.page_load_strategy = "eager"
    driver = uc.Chrome(options=options, headless=HEADLESS, use_subprocess=True)
    driver.set_page_load_timeout(60)
    return driver


def build_selenium_driver():
    options = webdriver.ChromeOptions()
    if HEADLESS:
        options.add_argument("--headless=new")
    for arg in common_arguments():
        options.add_argument(arg)
    options.add_argument(f"--user-agent={USER_AGENT}")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    # The price is rendered early; no need to wait for ads and trackers.
    options.page_load_strategy = "eager"

    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(60)
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"},
    )
    return driver


def build_driver():
    return build_uc_driver() if USE_UC else build_selenium_driver()


def parse_number(text):
    if text is None:
        return None
    cleaned = (
        text.replace(",", "")
        .replace("%", "")
        .replace("(", "")
        .replace(")", "")
        .replace("+", "")
        .replace("\u2212", "-")
        .strip()
    )
    if not cleaned:
        return None
    return float(cleaned)


def read_optional(driver, selector):
    elements = driver.find_elements(By.CSS_SELECTOR, selector)
    if not elements:
        return None
    try:
        return parse_number(elements[0].text)
    except ValueError:
        return None


def wait_for_challenge(driver, code):
    """Cloudflare shows a 'Just a moment...' page first. It usually clears by itself."""
    if "just a moment" not in driver.title.lower():
        return
    log.info("Bot check page shown for %s, waiting...", code)
    deadline = time.time() + CHALLENGE_TIMEOUT
    while time.time() < deadline:
        time.sleep(2)
        if "just a moment" not in driver.title.lower():
            log.info("Bot check passed for %s", code)
            return
    raise TimeoutException("bot check page did not clear")


def fetch_instrument(driver, instrument):
    driver.get(instrument["url"])
    wait_for_challenge(driver, instrument["code"])

    element = WebDriverWait(driver, 30).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, PRICE_SELECTOR))
    )
    price = parse_number(element.text)
    if price is None or price <= 0:
        raise ValueError(f"Unexpected price value: {element.text!r}")

    return {
        "code": instrument["code"],
        "name": instrument["name"],
        "price": price,
        "change": read_optional(driver, CHANGE_SELECTOR),
        "change_pct": read_optional(driver, CHANGE_PCT_SELECTOR),
        "currency": instrument["currency"],
        "unit": instrument["unit"],
        "source_url": instrument["url"],
    }


def save_debug_screenshot(driver, code):
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(LOG_DIR, f"{code.lower()}_{stamp}.png")
        driver.save_screenshot(path)
        log.info("Saved screenshot %s (page title: %r)", path, driver.title)
    except WebDriverException:
        pass


def scrape_instrument(instrument):
    """Each attempt uses a fresh browser, so a blocked session does not affect the next try."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        driver = build_driver()
        try:
            row = fetch_instrument(driver, instrument)
            save_price(row)
            log.info(
                "%s: %s %s (%s%%)",
                row["name"], row["price"], row["currency"], row["change_pct"],
            )
            return True
        except (TimeoutException, WebDriverException, ValueError) as exc:
            message = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
            log.warning(
                "%s attempt %d/%d failed: %s",
                instrument["code"], attempt, MAX_ATTEMPTS, message or type(exc).__name__,
            )
            if attempt == MAX_ATTEMPTS:
                save_debug_screenshot(driver, instrument["code"])
        finally:
            driver.quit()

        time.sleep(random.uniform(5, 10) * attempt)
    return False


def run():
    init_db()
    failed = []

    for index, instrument in enumerate(INSTRUMENTS):
        if index:
            time.sleep(random.uniform(3, 7))
        if not scrape_instrument(instrument):
            failed.append(instrument["code"])

    if failed:
        log.error("Failed to fetch: %s", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run())
