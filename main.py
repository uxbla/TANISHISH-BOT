
import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from config import BOT_TOKEN, ADMIN_IDS, FREE_DAILY_LIMIT, PREMIUM_DAILY_LIMIT
from database import (
    init_db, get_user, touch_user, get_usage, add_usage,
    get_history, add_message, clear_history, set_language
)
from ai import ask_ai

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()


def main_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="🤖 AI bilan suhbat", callback_data="chat")
    kb.button(text="🧠 Xotiram", callback_data="memory")
    kb.button(text="📚 Suhbatlar tarixi", callback_data="history")
    kb.button(text="🌐 Til", callback_data="language")
    kb.button(text="💎 Tariflar", callback_data="plans")
    kb.button(text="👤 Profil", callback_data="profile")
    kb.adjust(1, 2, 1, 2)
    return kb.as_markup()


def back_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Bosh menyu", callback_data="home")
    return kb.as_markup()


def language_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="🇺🇿 O‘zbekcha", callback_data="lang:uz")
    kb.button(text="🇷🇺 Русский", callback_data="lang:ru")
    kb.button(text="🇬🇧 English", callback_data="lang:en")
    kb.button(text="⬅️ Orqaga", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()


def welcome_text(user):
    first = user.first_name or "foydalanuvchi"
    return (
        f"Salom, <b>{first}</b>!\n\n"
        "Men <b>TELEGRAM AI</b>, shaxsiy sun’iy "
        "intellekt yordamchingizman.\n\n"
        "Savol bering, matn yozdiring yoki tarjima qildiring."
    )


@dp.message(CommandStart())
async def start(message: Message):
    await touch_user(
        message.from_user.id,
        message.from_user.first_name or ""
    )
    await message.answer(
        welcome_text(message.from_user),
        reply_markup=main_menu()
    )


@dp.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "<b>TELEGRAM AI yordam</b>\n\n"
        "• Oddiy xabar yuboring — AI javob beradi.\n"
        "• /start — bosh menyu\n"
        "• /clear — suhbat tarixini tozalash\n"
        "• /help — yordam"
    )


@dp.message(Command("clear"))
async def clear_command(message: Message):
    await clear_history(message.from_user.id)
    await message.answer("Suhbat tarixi tozalandi.")


@dp.callback_query(F.data == "home")
async def home(callback: CallbackQuery):
    await callback.message.edit_text(
        welcome_text(callback.from_user),
        reply_markup=main_menu()
    )
    await callback.answer()


@dp.callback_query(F.data == "chat")
async def chat_mode(callback: CallbackQuery):
    await callback.message.answer(
        "✍️ Xabaringizni yuboring. Men javob beraman."
    )
    await callback.answer()


@dp.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery):
    user = await get_user(callback.from_user.id)
    tier = "PREMIUM" if user and user["is_premium"] else "FREE"
    used = await get_usage(callback.from_user.id)
    limit = (
        PREMIUM_DAILY_LIMIT
        if tier == "PREMIUM"
        else FREE_DAILY_LIMIT
    )

    await callback.message.edit_text(
        f"<b>👤 Profil</b>\n\n"
        f"Ism: {callback.from_user.full_name}\n"
        f"Telegram ID: <code>{callback.from_user.id}</code>\n"
        f"Tarif: <b>{tier}</b>\n"
        f"So‘rovlar: {used}/{limit}",
        reply_markup=back_menu()
    )
    await callback.answer()


@dp.callback_query(F.data == "history")
async def history(callback: CallbackQuery):
    rows = await get_history(callback.from_user.id, limit=8)

    if not rows:
        text = "Hozircha saqlangan suhbat yo‘q."
    else:
        lines = []
        for row in rows:
            role = "Siz" if row["role"] == "user" else "AI"
            snippet = (
                row["content"]
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            lines.append(f"<b>{role}:</b> {snippet[:240]}")

        text = "<b>📚 Oxirgi xabarlar</b>\n\n"
        text += "\n\n".join(lines)

    await callback.message.edit_text(
        text,
        reply_markup=back_menu()
    )
    await callback.answer()


@dp.callback_query(F.data == "memory")
async def memory_info(callback: CallbackQuery):
    await callback.message.edit_text(
        "<b>🧠 Shaxsiy xotira</b>\n\n"
        "Bot suhbat tarixidan kontekst oladi. "
        "Alohida boshqariladigan xotira keyingi versiyada qo‘shiladi.",
        reply_markup=back_menu()
    )
    await callback.answer()


@dp.callback_query(F.data == "language")
async def language(callback: CallbackQuery):
    await callback.message.edit_text(
        "Interfeys tilini tanlang:",
        reply_markup=language_menu()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("lang:"))
async def set_lang(callback: CallbackQuery):
    code = callback.data.split(":", 1)[1]
    await set_language(callback.from_user.id, code)

    labels = {
        "uz": "O‘zbekcha",
        "ru": "Русский",
        "en": "English"
    }

    await callback.message.edit_text(
        f"Til tanlandi: <b>{labels[code]}</b>",
        reply_markup=back_menu()
    )
    await callback.answer()


@dp.callback_query(F.data == "plans")
async def plans(callback: CallbackQuery):
    await callback.message.edit_text(
        "<b>💎 TELEGRAM AI tariflari</b>\n\n"
        "<b>FREE</b>\n"
        f"• Kuniga {FREE_DAILY_LIMIT} ta AI so‘rovi\n"
        "• Asosiy AI suhbat\n"
        "• Suhbat tarixi\n\n"
        "<b>PREMIUM</b>\n"
        f"• Kuniga {PREMIUM_DAILY_LIMIT} ta AI so‘rovi\n"
        "• Kengaytirilgan imkoniyatlar\n\n"
        "Premium to‘lovi hali ulanmagan.",
        reply_markup=back_menu()
    )
    await callback.answer()


@dp.message(F.text)
async def handle_text(message: Message):
    user_id = message.from_user.id

    await touch_user(
        user_id,
        message.from_user.first_name or ""
    )

    user = await get_user(user_id)
    premium = bool(user and user["is_premium"])

    limit = (
        PREMIUM_DAILY_LIMIT
        if premium
        else FREE_DAILY_LIMIT
    )

    used = await get_usage(user_id)

    if used >= limit:
        await message.answer(
            "Kunlik limitingiz tugadi. "
            "Limit ertaga yangilanadi."
        )
        return

    status = await message.answer(
        "🤖 Javob tayyorlanmoqda..."
    )

    history_rows = await get_history(user_id, limit=12)

    messages = [
        {"role": row["role"], "content": row["content"]}
        for row in history_rows
    ]

    messages.append({
        "role": "user",
        "content": message.text
    })

    try:
        answer = await ask_ai(messages)

        await add_message(user_id, "user", message.text)
        await add_message(user_id, "assistant", answer)
        await add_usage(user_id)

        await status.edit_text(answer)

    except Exception:
        logging.exception("AI request failed")
        await status.edit_text(
            "AI xizmatiga ulanib bo‘lmadi. "
            "Keyinroq qayta urinib ko‘ring."
        )


@dp.message()
async def unsupported(message: Message):
    await message.answer(
        "Hozircha matnli xabarlarni qabul qilaman."
    )


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan.")

    await init_db()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        )
    )

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
