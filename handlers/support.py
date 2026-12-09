from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from config.settings import ADMIN_IDS
from database.db import create_support_ticket, get_support_ticket

router = Router()


class SupportStates(StatesGroup):
    waiting_for_message = State()
    waiting_for_reply = State()


@router.callback_query(F.data == "user_support")
async def open_support(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SupportStates.waiting_for_message)
    await callback.message.edit_text(
        "🎧 پشتیبانی\n\nپیام یا مشکل خود را در یک پیام ارسال کن:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 بازگشت", callback_data="user_main_menu")
        ]])
    )
    await callback.answer()


@router.callback_query(F.data == "support_ticket")
async def open_support_ticket(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SupportStates.waiting_for_message)
    await callback.message.edit_text(
        "🎫 ثبت تیکت پشتیبانی\n\nپیام یا مشکل خود را ارسال کن:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 بازگشت", callback_data="user_support")
        ]])
    )
    await callback.answer()


@router.message(StateFilter(SupportStates.waiting_for_message))
async def receive_support_message(message: Message, state: FSMContext, bot):
    if not message.text:
        await message.answer("لطفاً پیام پشتیبانی را به‌صورت متن ارسال کن.")
        return

    ticket_id = await create_support_ticket(message.from_user.id, message.text.strip())
    await state.clear()

    for admin_id in ADMIN_IDS:
        await bot.send_message(
            admin_id,
            f"🎫 تیکت جدید #{ticket_id}\n"
            f"کاربر: {message.from_user.full_name} ({message.from_user.id})\n\n"
            f"{message.text}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="✍️ پاسخ", callback_data=f"support_reply:{ticket_id}")
            ]])
        )

    await message.answer("✅ تیکت شما ثبت شد. پاسخ پشتیبانی برایتان ارسال می‌شود.")


@router.callback_query(F.data.startswith("support_reply:"))
async def start_support_reply(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    ticket_id = callback.data.split(":", 1)[1]
    await state.update_data(reply_ticket_id=ticket_id)
    await state.set_state(SupportStates.waiting_for_reply)
    await callback.message.answer(f"پاسخ تیکت #{ticket_id} را ارسال کن:")
    await callback.answer()


@router.message(StateFilter(SupportStates.waiting_for_reply))
async def send_support_reply(message: Message, state: FSMContext, bot):
    if message.from_user.id not in ADMIN_IDS:
        return
    if not message.text:
        await message.answer("پاسخ باید متنی باشد.")
        return

    data = await state.get_data()
    ticket = await get_support_ticket(int(data["reply_ticket_id"]))
    if not ticket:
        await state.clear()
        await message.answer("تیکت پیدا نشد.")
        return

    await bot.send_message(
        ticket[1],
        f"🎧 پاسخ پشتیبانی برای تیکت #{ticket[0]}:\n\n{message.text}"
    )
    await state.clear()
    await message.answer("✅ پاسخ برای کاربر ارسال شد.")
