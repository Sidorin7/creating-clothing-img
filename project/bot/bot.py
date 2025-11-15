import logging
import os

import httpx
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from .keyboards import main_menu_keyboard

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://localhost:8000")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://example.com")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = main_menu_keyboard(WEBAPP_URL)
    await update.message.reply_text(
        "Upload your clothing photos to build personalized outfits.",
        reply_markup=keyboard,
    )


async def look(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user or not update.message or not update.message.photo:
        return
    await update.message.reply_text("Processing photo...")
    photo = update.message.photo[-1]
    tg_file = await photo.get_file()
    photo_bytes = await tg_file.download_as_bytearray()
    form_data = {
        "user_id": str(user.id),
    }
    files = {"file": ("clothing.jpg", bytes(photo_bytes), "image/jpeg")}
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{BACKEND_BASE_URL}/api/upload", data=form_data, files=files
            )
        response.raise_for_status()
        data = response.json()
        await update.message.reply_text(
            f"Saved {data['type']} in {', '.join(data['colors'])} ({data['style']})."
        )
    except httpx.HTTPError as exc:
        logger.error("Upload failed: %s", exc)
        await update.message.reply_text("Failed to process the photo, please try again.")


async def show_outfits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user:
        return
    await update.message.reply_text("Fetching your generated outfits...")
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{BACKEND_BASE_URL}/api/outfits", params={"user_id": user.id}
            )
        response.raise_for_status()
        outfits = response.json()
    except httpx.HTTPError as exc:
        logger.error("Fetch outfits failed: %s", exc)
        await update.message.reply_text("Unable to load outfits right now.")
        return
    if not outfits:
        await update.message.reply_text("No outfits yet. Use the WebApp to create some.")
        return
    for outfit in outfits[:5]:
        await update.message.reply_photo(
            photo=f"{BACKEND_BASE_URL}{outfit['image_url']}",
            caption=outfit["prompt"],
        )


def build_application() -> Application:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("look", look))
    application.add_handler(CommandHandler("outfits", show_outfits))
    application.add_handler(
        MessageHandler(filters.PHOTO & ~filters.COMMAND, handle_photo)
    )
    return application


def main():
    application = build_application()
    application.run_polling()


if __name__ == "__main__":
    main()