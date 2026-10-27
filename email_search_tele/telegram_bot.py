# telegram_bot.py
import os
import asyncio
import logging
import traceback

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

# Load .env BEFORE importing anything that reads env vars
load_dotenv()

from run import run_agent

TOKEN = os.getenv("TELEGRAM_TOKEN")
DEFAULT_RECIPIENT = os.getenv("DEFAULT_RECIPIENT_EMAIL")
AGENT_TIMEOUT = int(os.getenv("AGENT_TIMEOUT", "180"))
ALLOWED = {c.strip() for c in os.getenv("ALLOWED_CHAT_IDS", "").split(",") if c.strip()}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
# Keep logs readable
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("googleapiclient.discovery_cache").setLevel(logging.ERROR)
logging.getLogger("telegram.ext.Application").setLevel(logging.INFO)

logger = logging.getLogger("telegram")


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 Hi! Send me a task in plain English, for example:\n\n"
        "  • Find the current F1 driver standings and email them to "
        "priazbusiness1990@gmail.com\n"
        "  • Summarize https://theschoolof.ai and email me the sheet\n\n"
        "I'll search, build a Google Sheet, and email the link."
    )


async def _run_and_reply(chat_id: int, text: str, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        answer = await asyncio.wait_for(
            run_agent(
                user_input=text,
                thread_id=f"tg-{chat_id}",       # per-chat state
                default_recipient=DEFAULT_RECIPIENT,
            ),
            timeout=AGENT_TIMEOUT,
        )
        # Telegram has a 4096-char limit per message — chunk if needed
        reply = f"✅ {answer}"
        for i in range(0, len(reply), 4000):
            await context.bot.send_message(chat_id=chat_id, text=reply[i:i+4000])
    except asyncio.TimeoutError:
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"⚠️ Timed out after {AGENT_TIMEOUT}s. Try a simpler request.",
        )
    except Exception as e:
        logger.error("agent failed:\n%s", traceback.format_exc())
        await context.bot.send_message(chat_id=chat_id, text=f"❌ Agent failed: {e}")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    user = update.effective_user

    if ALLOWED and str(chat_id) not in ALLOWED:
        logger.warning("Blocked unauthorized chat_id=%s user=%s", chat_id, user)
        await update.message.reply_text("⛔ Not authorized.")
        return

    text = (update.message.text or "").strip()
    if not text:
        return

    logger.info("Message from chat_id=%s user=%s: %s", chat_id, user.username, text)

    await update.message.reply_text(
        "🤖 Working on it… (this can take 30–90 seconds; I'll reply here when done)"
    )
    # Fire-and-forget so the polling loop stays responsive
    context.application.create_task(_run_and_reply(chat_id, text, context))


def main() -> None:
    if not TOKEN:
        raise RuntimeError(
            "TELEGRAM_TOKEN missing from .env — get one from @BotFather on Telegram"
        )
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    logger.info("🤖 Telegram bot is polling. Open Telegram and send /start to your bot.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()