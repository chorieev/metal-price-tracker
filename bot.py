import asyncio
import html
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from config import BOT_TOKEN, STALE_AFTER_HOURS, TIMEZONE
from db import init_db, latest_prices, price_history
from export import build_workbook

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")

LOCAL_TZ = ZoneInfo(TIMEZONE)

KEYBOARD = InlineKeyboardMarkup(
    [
        [InlineKeyboardButton("Current prices", callback_data="price")],
        [
            InlineKeyboardButton("Excel: last 7 days", callback_data="excel:7"),
            InlineKeyboardButton("Excel: all data", callback_data="excel:0"),
        ],
    ]
)

HELP_TEXT = (
    "<b>Aluminium &amp; PVC price tracker</b>\n\n"
    "Prices are collected from investing.com on a schedule and stored in a database.\n\n"
    "/price - latest prices\n"
    "/excel - download full history as Excel\n"
    "/excel 30 - download the last 30 days\n"
)


def fmt_number(value, digits=2):
    return f"{float(value):,.{digits}f}"


def format_prices(rows):
    if not rows:
        return "No data yet. The first scheduled update has not run."

    lines = ["<b>Latest prices</b>\n"]
    newest = None
    for row in rows:
        fetched = row["fetched_at"]
        newest = fetched if newest is None or fetched > newest else newest

        line = (
            f"<b>{html.escape(row['name'])}</b>\n"
            f"{fmt_number(row['price'])} {row['currency']} per {row['unit']}"
        )
        if row["change"] is not None and row["change_pct"] is not None:
            sign = "+" if row["change"] >= 0 else ""
            line += f"  ({sign}{fmt_number(row['change'])}, {sign}{fmt_number(row['change_pct'])}%)"
        line += f"\nUpdated: {fetched.astimezone(LOCAL_TZ):%Y-%m-%d %H:%M}"
        lines.append(line + "\n")

    if newest and datetime.now(timezone.utc) - newest > timedelta(hours=STALE_AFTER_HOURS):
        lines.append(
            "<i>Note: no fresh data for a while. The market may be closed "
            "(weekend or holiday).</i>"
        )

    lines.append(f"<i>Time zone: {TIMEZONE}</i>")
    return "\n".join(lines)


async def send_prices(message):
    rows = await asyncio.to_thread(latest_prices)
    await message.reply_text(format_prices(rows), parse_mode=ParseMode.HTML, reply_markup=KEYBOARD)


async def send_excel(message, days):
    latest, history = await asyncio.gather(
        asyncio.to_thread(latest_prices),
        asyncio.to_thread(price_history, days or None),
    )
    if not history:
        await message.reply_text("No data for this period yet.")
        return

    buffer = await asyncio.to_thread(build_workbook, latest, history)
    stamp = datetime.now(LOCAL_TZ).strftime("%Y-%m-%d_%H-%M")
    period = f"last {days} days" if days else "full history"
    await message.reply_document(
        document=buffer,
        filename=f"prices_{stamp}.xlsx",
        caption=f"Aluminium and PVC prices, {period} ({len(history)} records)",
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML, reply_markup=KEYBOARD)


async def price_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_prices(update.message)


async def excel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    days = 0
    if context.args:
        try:
            days = max(int(context.args[0]), 0)
        except ValueError:
            await update.message.reply_text("Usage: /excel or /excel 30")
            return
    await send_excel(update.message, days)


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "price":
        await send_prices(query.message)
    elif query.data.startswith("excel:"):
        await send_excel(query.message, int(query.data.split(":")[1]))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.exception("Error while handling update", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text("Something went wrong. Please try again later.")


async def post_init(app: Application):
    await app.bot.set_my_commands(
        [
            BotCommand("price", "Latest prices"),
            BotCommand("excel", "Download Excel"),
            BotCommand("start", "Help"),
        ]
    )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Check your .env file.")
    init_db()

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("price", price_command))
    app.add_handler(CommandHandler("excel", excel_command))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_error_handler(on_error)

    log.info("Bot started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
