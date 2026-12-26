import asyncio
import logging
import os
import re
from datetime import datetime, timedelta

from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import ChatPermissions

# Tokenni Render Environment Variables bo'limidan oladi
TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()

# TAQIQLANGAN SO'ZLAR RO'YXATI
BAD_WORDS = [
    "jalab", "jalap", "fohisha", "foxisha", "qo'toq", "qotoq", "kotoq",
    "sikay", "sikey", "sikish", "siktir", "am", "yiban", "eblan", "dalbayob",
    "dolboyob", "gandon", "pidaraz", "pidaras", "suka", "blyat", "blya",
    "xuy", "хуй", "пизда", "ебать", "бля", "сука", "гандон", "пидор",
    "далбаеб", "долбоеб", "fuck", "bitch", "asshole", "dick", "pussy",
    "haromi", "xaromi", "itdan tarqagan", "soska",
    "sotiladi", "sotaman", "sotib olaman", "arzon narxda", "chegirma", "aksiya",
    "zakaz", "buyurtma", "dostavka", "yetkazib berish", "optom", "dona",
    "kredit", "qarz", "pul ishlash", "onlayn daromad", "sarmoya", "treyding",
    "stavka", "bukmeker", "1xbet", "mostbet", "melbet", "linebet", "pinup",
    "kazino", "casino", "aviator", "kanalga obuna", "obuna bo'ling", "lichkaga",
    "lichka", "adminga yozing", "murojaat uchun", "reklama", "piar", "nakrutka",
    "konkurs", "giveaway", "yutuqli o'yin", "vakansiya", "ish bor", "ishga taklif",
    "продам", "куплю", "реклама", "заработок", "ставки", "казино", "подпишись",
    "psixotrop", "narkotik", "nasha", "geroin", "tramadol", "lirika", "tropikamid",
    "qurol", "pichoq", "soxta hujjat", "diplom sotiladi", "prava sotiladi",
    "18+", "porno", "porn", "xxx", "intim", "eskort"
]

FORBIDDEN_PATTERNS = [
    r"(https?://|www\.|t\.me/|telegram\.me/|@\w+)",
    r"\+?\d{1,3}[\s\-]?\(?\d{2,3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}",
    r"\b\d+\s?(so'm|som|sum|ming|mln|million|\$|usd|rub|rubl)\b",
    r"(8600|9860|5614|4000|5440)[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}",
]


def check_violation(message: types.Message) -> str | None:
    text = (message.text or message.caption or "").lower()

    entities = message.entities or message.caption_entities or []
    for entity in entities:
        if entity.type in ("url", "text_link", "mention", "text_mention"):
            return "havola yoki reklama"

    if message.forward_from_chat:
        return "boshqa kanal/guruhdan uzatilgan reklama"

    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, text):
            return "havola, telefon raqam yoki savdo e'loni"

    for word in BAD_WORDS:
        if re.search(rf"\b{re.escape(word)}", text):
            return "taqiqlangan so'z yoki reklama"

    return None


# 1. GURUH STATISTIKASI VA OBUNACHILAR SONINI KO'RSATISH (/stat yoki /members)
@dp.message(Command("stat", "members"), F.chat.type.in_({"group", "supergroup"}))
async def group_stats(message: types.Message):
    try:
        total_members = await bot.get_chat_member_count(message.chat.id)
        admins = await bot.get_chat_administrators(message.chat.id)
        admin_list = "\n".join(
            [f"• {admin.user.full_name}" for admin in admins if not admin.user.is_bot]
        )

        stat_text = (
            f"📊 <b>Guruh statistikasi:</b>\n\n"
            f"👥 <b>Jami obunachilar:</b> {total_members} ta\n"
            f"🛡 <b>Adminlar soni:</b> {len(admins)} ta\n\n"
            f"👮‍♂️ <b>Adminlar ro‘yxati:</b>\n{admin_list}"
        )
        await message.answer(stat_text, parse_mode="HTML")
    except Exception as e:
        await message.answer(f"Statistikani olishda xatolik: {e}")


# 2. YANGI OBUNACHI QO'SHILGANDA SONINI KO'RSATISH VA TIZIM XABARINI O'CHIRISH
@dp.message(F.new_chat_members)
async def on_user_join(message: types.Message):
    try:
        await message.delete()
        total_members = await bot.get_chat_member_count(message.chat.id)
        new_names = ", ".join([user.mention_html() for user in message.new_chat_members])

        welcome = await message.answer(
            f"👋 Xush kelibsiz, {new_names}!\n"
            f"👥 Guruhimiz obunachilari soni: <b>{total_members} ta</b> bo‘ldi.",
            parse_mode="HTML"
        )
        await asyncio.sleep(10)
        await welcome.delete()
    except Exception as e:
        logging.error(f"Yangi a'zo xabarida xato: {e}")


# Guruhdan chiqib ketganlar xabarini o'chirish
@dp.message(F.left_chat_member)
async def on_user_leave(message: types.Message):
    try:
        await message.delete()
    except Exception as e:
        logging.error(f"Chiqish xabarini o'chirishda xato: {e}")


# /mute buyrug'i
@dp.message(Command("mute"), F.chat.type.in_({"group", "supergroup"}))
async def mute_user(message: types.Message):
    member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    if member.status not in ("administrator", "creator"):
        return

    if not message.reply_to_message:
        await message.reply("Cheklash uchun foydalanuvchi xabariga reply qilib `/mute 15` yozing.")
        return

    args = message.text.split()
    minutes = int(args[1]) if len(args) > 1 and args[1].isdigit() else 15
    target_user = message.reply_to_message.from_user

    try:
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target_user.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=datetime.now() + timedelta(minutes=minutes)
        )
        await message.answer(f"🚫 {target_user.full_name} {minutes} daqiqaga cheklandi.")
    except Exception as e:
        await message.answer(f"Xatolik: {e}")


# /unmute buyrug'i
@dp.message(Command("unmute"), F.chat.type.in_({"group", "supergroup"}))
async def unmute_user(message: types.Message):
    member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    if member.status not in ("administrator", "creator"):
        return

    if not message.reply_to_message:
        return

    target_user = message.reply_to_message.from_user
    try:
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target_user.id,
            permissions=ChatPermissions(
                can_send_messages=True,
                can_send_media_messages=True,
                can_send_other_messages=True
            )
        )
        await message.answer(f"✅ {target_user.full_name} uchun cheklov olib tashlandi.")
    except Exception as e:
        await message.answer(f"Xatolik: {e}")


# Asosiy nazorat funksiyasi
@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def moderate_messages(message: types.Message):
    member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    if member.status in ("administrator", "creator"):
        return

    reason = check_violation(message)
    if reason:
        try:
            await message.delete()
            warn = await message.answer(
                f"⚠️ {message.from_user.mention_html()}, guruhda <b>{reason}</b> tarqatish taqiqlangan!",
                parse_mode="HTML"
            )
            await asyncio.sleep(5)
            await warn.delete()
        except Exception as e:
            logging.error(f"Moderatsiya xatosi: {e}")


# RENDER VA UPTIMEROBOT UCHUN VEB-SERVER
async def handle_ping(request):
    return web.Response(text="Bot 24/7 ishlamoqda!")


async def start_web_server():
    app = web.Application()
    app.router.add_get('/', handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    logging.info(f"Veb-server {port}-portda ishga tushdi.")


async def main():
    await start_web_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
