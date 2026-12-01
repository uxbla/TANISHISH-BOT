
import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

import database as db
from config import BOT_TOKEN


logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# REGISTRATION
class Register(StatesGroup):
    name = State()
    country = State()
    age = State()
    gender = State()


# KEYBOARDS
def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔍 Suhbatdosh qidirish")],
            [
                KeyboardButton(text="⏭ Keyingi"),
                KeyboardButton(text="🛑 To‘xtatish")
            ]
        ],
        resize_keyboard=True
    )


def gender_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="O‘g‘il"),
                KeyboardButton(text="Qiz")
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


def age_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="13-15"),
                KeyboardButton(text="16-17")
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )


# START
@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()

    user = await db.get_user(message.from_user.id)

    if user:
        await message.answer(
            "Xush kelibsiz!\n"
            "Suhbat boshlash uchun qidiruvni bosing.",
            reply_markup=main_keyboard()
        )
        return

    await message.answer(
        "BRUZ RANDOM CHAT\n\n"
        "Tasodifiy insonlar bilan suhbatlashing!\n\n"
        "Avval ismingizni kiriting:",
        reply_markup=ReplyKeyboardRemove()
    )

    await state.set_state(Register.name)


# NAME
@dp.message(Register.name)
async def get_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()

    if len(name) < 2 or len(name) > 30:
        await message.answer(
            "Ism 2-30 ta belgidan iborat bo‘lishi kerak."
        )
        return

    await state.update_data(name=name)

    await message.answer("Qaysi mamlakatdansiz?")
    await state.set_state(Register.country)


# COUNTRY
@dp.message(Register.country)
async def get_country(message: Message, state: FSMContext):
    country = (message.text or "").strip()

    if len(country) < 2 or len(country) > 50:
        await message.answer("Mamlakat nomini kiriting.")
        return

    await state.update_data(country=country)

    await message.answer(
        "Yoshingizni tanlang:",
        reply_markup=age_keyboard()
    )

    await state.set_state(Register.age)


# AGE
@dp.message(Register.age)
async def get_age(message: Message, state: FSMContext):
    age = (message.text or "").strip()

    if age not in ["13-15", "16-17"]:
        await message.answer("Tugmalardan birini tanlang.")
        return

    await state.update_data(age=age)

    await message.answer(
        "Jinsingizni tanlang:",
        reply_markup=gender_keyboard()
    )

    await state.set_state(Register.gender)


# GENDER
@dp.message(Register.gender)
async def get_gender(message: Message, state: FSMContext):
    gender = (message.text or "").strip()

    if gender not in ["O‘g‘il", "Qiz"]:
        await message.answer("Tugmalardan birini tanlang.")
        return

    data = await state.get_data()

    await db.save_user(
        user_id=message.from_user.id,
        name=data["name"],
        country=data["country"],
        age_group=data["age"],
        gender=gender
    )

    await state.clear()

    await message.answer(
        "Ro‘yxatdan o‘tish tugadi!\n\n"
        "Endi suhbat boshlashingiz mumkin.",
        reply_markup=main_keyboard()
    )


# SEARCH
async def search_partner(message: Message):
    user_id = message.from_user.id

    user = await db.get_user(user_id)

    if not user:
        await message.answer("Avval /start bosing.")
        return

    current_partner = await db.get_partner(user_id)

    if current_partner:
        await message.answer(
            "Siz allaqachon suhbatdasiz. /stop bosing."
        )
        return

    await db.set_searching(user_id, True)

    partner_id = await db.find_partner(user_id)

    if not partner_id:
        await message.answer(
            "🔍 Suhbatdosh qidirilmoqda...\n"
            "Biroz kuting.",
            reply_markup=main_keyboard()
        )
        return

    partner = await db.get_user(partner_id)

    if not partner:
        await db.set_searching(user_id, False)
        await message.answer("Qidiruvda xatolik. Qayta urinib ko‘ring.")
        return

    await db.create_chat(user_id, partner_id)

    await message.answer(
        "🎉 Suhbatdosh topildi!\n\n"
        f"Ismi: {partner['name']}\n"
        f"Mamlakati: {partner['country']}\n"
        f"Yosh oralig‘i: {partner['age_group']}\n"
        f"Jinsi: {partner['gender']}\n\n"
        "Suhbatni boshlashingiz mumkin!"
    )

    try:
        await bot.send_message(
            partner_id,
            "🎉 Sizga suhbatdosh topildi!\n\n"
            f"Ismi: {user['name']}\n"
            f"Mamlakati: {user['country']}\n"
            f"Yosh oralig‘i: {user['age_group']}\n"
            f"Jinsi: {user['gender']}\n\n"
            "Suhbatni boshlashingiz mumkin!"
        )
    except Exception:
        await db.end_chat(user_id)
        await message.answer(
            "Suhbatdosh bilan bog‘lanib bo‘lmadi."
        )


@dp.message(Command("search"))
@dp.message(F.text == "🔍 Suhbatdosh qidirish")
async def search_command(message: Message):
    await search_partner(message)


# NEXT
@dp.message(Command("next"))
@dp.message(F.text == "⏭ Keyingi")
async def next_command(message: Message):
    partner_id = await db.end_chat(message.from_user.id)

    if partner_id:
        try:
            await bot.send_message(
                partner_id,
                "Suhbatdoshingiz boshqa suhbatdosh qidirmoqda.",
                reply_markup=main_keyboard()
            )
        except Exception:
            pass

    await search_partner(message)


# STOP
@dp.message(Command("stop"))
@dp.message(F.text == "🛑 To‘xtatish")
async def stop_command(message: Message):
    partner_id = await db.end_chat(message.from_user.id)

    if partner_id:
        try:
            await bot.send_message(
                partner_id,
                "Suhbatdoshingiz suhbatni tugatdi.",
                reply_markup=main_keyboard()
            )
        except Exception:
            pass

    await message.answer(
        "Suhbat tugatildi.",
        reply_markup=main_keyboard()
    )


# MESSAGE RELAY
@dp.message()
async def relay_message(message: Message):
    user_id = message.from_user.id

    partner_id = await db.get_partner(user_id)

    if not partner_id:
        await message.answer(
            "Hozir suhbatdoshingiz yo‘q.\n"
            "Qidiruv tugmasini bosing."
        )
        return

    try:
        await message.copy_to(partner_id)
    except Exception:
        await message.answer(
            "Xabar yuborilmadi. /next orqali qayta urinib ko‘ring."
        )


# RUN BOT
async def main():
    await db.init_db()

    print("BRUZ RANDOM CHAT ISHGA TUSHDI!")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
