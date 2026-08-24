import asyncio
import html
import io
import logging
import os
import sys
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatAction, ParseMode
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, BufferedInputFile
import qrcode
from qrcode.constants import ERROR_CORRECT_M
from aiohttp import web

# .env faylini yuklash
load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
PORT = os.getenv("PORT")

# Logging sozlash
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

dp = Dispatcher()


def generate_qr_image(text: str) -> io.BytesIO:
    """Matn yoki havola asosida QR kod rasmini BytesIO ko'rinishida yaratadi."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(text)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format="PNG")
    img_byte_arr.seek(0)
    return img_byte_arr


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    """/start buyrug'i uchun handler."""
    user_name = message.from_user.full_name if message.from_user else "Foydalanuvchi"
    welcome_text = (
        f"Assalomu alaykum, <b>{html.escape(user_name)}</b>! 👋\n\n"
        f"Men <b>QR Code Bot</b>man. 📲\n\n"
        f"Menga istalgan <b>havola (link)</b> yoki <b>matn</b> yuboring, "
        f"men sizga uning QR kodini yaratib beraman!"
    )
    await message.answer(welcome_text, parse_mode=ParseMode.HTML)


@dp.message(Command("help"))
async def command_help_handler(message: Message) -> None:
    """/help buyrug'i uchun handler."""
    help_text = (
        "ℹ️ <b>Botdan foydalanish yo'riqnomasi:</b>\n\n"
        "1. Menga istalgan havola (masalan: <code>https://t.me/telegram</code>) yoki matn yuboring.\n"
        "2. Bot sizga bir necha soniyada QR kod rasmini jo'natadi.\n\n"
        "Har qanday havolani ochish uchun telefon kamerasi yoki QR skaneridan foydalanishingiz mumkin."
    )
    await message.answer(help_text, parse_mode=ParseMode.HTML)


@dp.message(F.text)
async def generate_qr_handler(message: Message, bot: Bot) -> None:
    """Foydalanuvchi yuborgan har qanday matn/linkdan QR kod yasaydi."""
    user_text = message.text.strip()
    
    if not user_text:
        await message.reply("Iltimos, bo'sh bo'lmagan matn yoki havola yuboring.")
        return

    await bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.UPLOAD_PHOTO)

    try:
        qr_bytes = generate_qr_image(user_text)
        preview_text = user_text if len(user_text) <= 100 else user_text[:97] + "..."
        caption = (
            f"✅ <b>QR-kodingiz tayyor!</b>\n\n"
            f"🔗 <b>Ma'lumot:</b> <code>{html.escape(preview_text)}</code>"
        )
        photo = BufferedInputFile(qr_bytes.getvalue(), filename="qrcode.png")
        await message.reply_photo(photo=photo, caption=caption, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"QR kod yaratishda xatolik: {e}")
        await message.reply("Kechirasiz, QR kod yaratishda xatolik yuz berdi. Qaytadan urinib ko'ring.")


async def main() -> None:
    if not TOKEN:
        logger.error("XATOLIK: .env faylida BOT_TOKEN ko'rsatilmagan!")
        return

    bot = Bot(token=TOKEN)
    runner = None

    if PORT:
        app = web.Application()
        
        async def ping_handler(request: web.Request):
            return web.Response(text="QR Code Bot is Active!")
        
        app.router.add_get("/", ping_handler)
        app.router.add_get("/health", ping_handler)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", int(PORT))
        await site.start()
        logger.info(f"Web server {PORT}-portda muvaffaqiyatli ishga tushdi.")

    try:
        await bot.delete_webhook(drop_pending_updates=False)
        logger.info("Bot Telegram polling rejimida ishga tushdi va xabarlarni kutmoqda...")
        await dp.start_polling(bot)
    finally:
        if runner:
            await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to'xtatildi.")
