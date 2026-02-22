import logging
from aiogram import Bot, Dispatcher, executor, types
from aiogram.types import ChatPermissions
from collections import defaultdict
import re
import asyncio
import time

API_TOKEN = "8575423623:AAEH37G9ejAUT7n-N95jTlpvW4_a_vWikks"
LOG_CHAT_ID = None  # вставь id чата для логов или оставь None

logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)

BAD_WORDS = ["мат1", "мат2"]
LINK_REGEX = r"(https?://|t.me/)"
FLOOD_LIMIT = 5  # сообщений
FLOOD_TIME = 10  # секунд

user_warns = defaultdict(int)
user_messages = defaultdict(int)
flood_tracker = defaultdict(list)

# ====== ЛОГ ======
async def log(text):
    if LOG_CHAT_ID:
        await bot.send_message(LOG_CHAT_ID, text)

# ====== ПРОВЕРКА АДМИНА ======
async def is_admin(message: types.Message):
    member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    return member.is_chat_admin()

# ====== ОСНОВНАЯ МОДЕРАЦИЯ ======
@dp.message_handler()
async def auto_moderation(message: types.Message):
    if message.chat.type == "private":
        return

    user_id = message.from_user.id
    chat_id = message.chat.id

    user_messages[(chat_id, user_id)] += 1

    text = message.text.lower() if message.text else ""

    # ===== АНТИФЛУД =====
    now = time.time()
    flood_tracker[(chat_id, user_id)].append(now)
    flood_tracker[(chat_id, user_id)] = [
        t for t in flood_tracker[(chat_id, user_id)] if now - t < FLOOD_TIME
    ]

    if len(flood_tracker[(chat_id, user_id)]) > FLOOD_LIMIT:
        await message.delete()
        await message.answer("🚫 Флуд запрещён")
        await log(f"Флуд: {message.from_user.full_name}")
        return

    # ===== КАПС =====
    if message.text and message.text.isupper() and len(message.text) > 5:
        await message.delete()
        await message.answer("🔇 Не пиши капсом")
        return

    # ===== АНТИМАТ =====
    if any(word in text for word in BAD_WORDS):
        await message.delete()
        user_warns[(chat_id, user_id)] += 1
        await message.answer(f"⚠️ Варн за мат ({user_warns[(chat_id, user_id)]}/3)")
        await log(f"Мат от {message.from_user.full_name}")

    # ===== АНТИСЫЛКИ =====
    if re.search(LINK_REGEX, text):
        if not await is_admin(message):
            await message.delete()
            await log(f"Ссылка от {message.from_user.full_name}")

    # ===== АВТООТВЕТЫ =====
    if "привет" in text:
        await message.reply("👋 Привет!")

# ====== ПРИВЕТСТВИЕ ======
@dp.message_handler(content_types=["new_chat_members"])
async def welcome(message: types.Message):
    for user in message.new_chat_members:
        await message.answer(f"👋 Добро пожаловать, {user.get_mention(as_html=True)}!",
                             parse_mode="HTML")
        await log(f"Новый участник: {user.full_name}")
    await message.delete()

# ====== REPORT ======
@dp.message_handler(commands=["report"])
async def report_user(message: types.Message):
    if not message.reply_to_message:
        await message.reply("Ответь на сообщение нарушителя.")
        return

    user = message.reply_to_message.from_user
    await message.answer("🚨 Репорт отправлен админам")
    await log(f"🚨 Репорт на {user.full_name} от {message.from_user.full_name}")

# ====== MUTE ======
@dp.message_handler(commands=["mute"])
async def mute_user(message: types.Message):
    if not await is_admin(message):
        return

    if not message.reply_to_message:
        return

    try:
        time_min = int(message.get_args())
    except:
        await message.reply("Пример: /mute 10")
        return

    user_id = message.reply_to_message.from_user.id

    await bot.restrict_chat_member(
        message.chat.id,
        user_id,
        ChatPermissions(can_send_messages=False)
    )

    await message.reply(f"🔇 Мут на {time_min} минут")
    await log(f"Мут {user_id} на {time_min} минут")

    await asyncio.sleep(time_min * 60)

    await bot.restrict_chat_member(
        message.chat.id,
        user_id,
        ChatPermissions(can_send_messages=True)
    )

# ====== CLEAN ======
@dp.message_handler(commands=["clean"])
async def clean_chat(message: types.Message):
    if not await is_admin(message):
        return

    try:
        count = int(message.get_args())
    except:
        await message.reply("Пример: /clean 10")
        return

    deleted = 0
    async for msg in bot.iter_history(message.chat.id, limit=count):
        try:
            await msg.delete()
            deleted += 1
        except:
            pass

    await message.answer(f"🧹 Удалено: {deleted}")

# ====== STATS ======
@dp.message_handler(commands=["stats"])
async def stats(message: types.Message):
    chat_id = message.chat.id

    top = sorted(
        [(uid, cnt) for (cid, uid), cnt in user_messages.items() if cid == chat_id],
        key=lambda x: x[1],
        reverse=True
    )[:5]

    text = "🏆 Топ активных:\n"

    for uid, cnt in top:
        member = await bot.get_chat_member(chat_id, uid)
        text += f"{member.user.full_name} — {cnt}\n"

    await message.answer(text)

if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True)
