from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.filters import StateFilter

from config.settings import ADMIN_IDS
from database.db import add_force_join_chat, get_force_join_chats, get_setting, set_setting, delete_force_join_chat
from modules.force_join import force_join_menu

router = Router()


class ForceJoinStates(StatesGroup):
    waiting_for_chat = State()
    waiting_for_text = State()


def is_admin(user_id):
    return user_id in ADMIN_IDS


@router.callback_query(F.data == "settings_force_join")
async def show_force_join_menu(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    status = await get_setting("force_join_enabled")
    status_text = "فعال ✅" if status == "1" else "غیرفعال ❌"
    await callback.message.edit_text(
        "🔐 مدیریت عضویت اجباری\n\n"
        f"وضعیت: {status_text}\n\nیک گزینه را انتخاب کن:",
        reply_markup=force_join_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "fj_add")
async def start_add_chat(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    await state.set_state(ForceJoinStates.waiting_for_chat)
    await callback.message.answer(
        "➕ افزودن کانال یا گروه عمومی\n\n"
        "آیدی عمومی یا لینک عمومی را بفرست.\n\n"
        "مثال:\n@MyChannel\nhttps://t.me/MyChannel"
    )
    await callback.answer()


@router.message(StateFilter(ForceJoinStates.waiting_for_chat))
async def receive_chat(message: Message, state: FSMContext, bot):
    if not is_admin(message.from_user.id):
        return
    if not message.text:
        await message.answer("آیدی کانال با @ یا آیدی عددی گروه را ارسال کن.")
        return

    chat_input = message.text.strip()
    is_public_username = chat_input.startswith("@")
    is_numeric_group = chat_input.startswith("-100") and chat_input[4:].isdigit()

    if not (is_public_username or is_numeric_group):
        await message.answer(
            "❌ ورودی نامعتبر است.\n\n"
            "برای کانال: @ChannelUsername\n"
            "برای گروه: -1001234567890"
        )
        return

    if is_public_username:
        username = chat_input[1:]
        if not username or not username.replace("_", "").isalnum():
            await message.answer("❌ آیدی عمومی معتبر نیست.")
            return
        lookup = chat_input
    else:
        lookup = int(chat_input)

    try:
        chat = await bot.get_chat(lookup)
        bot_member = await bot.get_chat_member(chat.id, (await bot.me()).id)
    except Exception:
        await message.answer(
            "❌ کانال یا گروه پیدا نشد یا ربات به آن دسترسی ندارد.\n"
            "مطمئن شو ربات را داخل آن ادمین کرده‌ای."
        )
        return

    if bot_member.status not in ("administrator", "creator"):
        await message.answer("❌ ربات باید در کانال یا گروه ادمین باشد.")
        return

    if is_public_username:
        if chat.type != "channel":
            await message.answer("❌ برای کانال، یک آیدی عمومی کانال با @ ارسال کن.")
            return
        invite_link = f"https://t.me/{chat.username}"
        display_id = f"@{chat.username}"
    else:
        if chat.type not in ("group", "supergroup"):
            await message.answer("❌ آیدی عددی باید مربوط به گروه باشد.")
            return
        try:
            invite = await bot.create_chat_invite_link(chat.id)
            invite_link = invite.invite_link
        except Exception:
            await message.answer("❌ ساخت لینک دعوت ممکن نشد؛ دسترسی ادمین ربات را بررسی کن.")
            return
        display_id = str(chat.id)

    await add_force_join_chat(
        chat_id=str(chat.id),
        chat_title=chat.title or display_id,
        chat_type=str(chat.type),
        invite_link=invite_link,
    )
    await state.clear()
    await message.answer(
        "✅ مورد عضویت اجباری ثبت شد.\n\n"
        f"نام: {chat.title}\n"
        f"شناسه: {display_id}\n"
        f"لینک عضویت: {invite_link}"
    )


@router.callback_query(F.data == "fj_list")
async def show_chat_list(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    chats = await get_force_join_chats()
    if not chats:
        await callback.message.answer("📋 هنوز هیچ کانال یا گروهی ثبت نشده است.")
        await callback.answer()
        return

    buttons = []
    for item in chats:
        db_id = item[0]
        title = item[2] or str(item[1])
        buttons.append([InlineKeyboardButton(text=f"🗑 حذف {title[:35]}", callback_data=f"fj_delete_{db_id}")])
    buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="settings_force_join")])
    await callback.message.answer(
        "📋 فهرست کانال‌ها و گروه‌ها:\n\nبرای حذف هر مورد، دکمه آن را انتخاب کن:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("fj_delete_"))
async def delete_chat(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    db_id = callback.data.removeprefix("fj_delete_")
    if not db_id.isdigit():
        await callback.answer("شناسه نامعتبر است.", show_alert=True)
        return
    await delete_force_join_chat(int(db_id))
    await callback.answer("✅ مورد انتخاب‌شده حذف شد.", show_alert=True)
    await callback.message.edit_reply_markup(reply_markup=None)


@router.callback_query(F.data == "fj_toggle")
async def toggle_force_join(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    current = await get_setting("force_join_enabled")
    new_value = "0" if current == "1" else "1"
    await set_setting("force_join_enabled", new_value)
    status = "فعال ✅" if new_value == "1" else "غیرفعال ❌"
    await callback.message.edit_text(
        "🔐 مدیریت عضویت اجباری\n\n"
        f"وضعیت: {status}\n\nیک گزینه را انتخاب کن:",
        reply_markup=force_join_menu(),
    )
    await callback.answer("وضعیت عضویت اجباری تغییر کرد.")


@router.callback_query(F.data == "fj_text")
async def start_edit_force_join_text(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    current_text = await get_setting("force_join_text")
    await state.set_state(ForceJoinStates.waiting_for_text)
    await callback.message.answer(
        "📝 تنظیم متن پیام عضویت اجباری\n\n"
        f"متن فعلی:\n{current_text}\n\nمتن جدید را ارسال کن:"
    )
    await callback.answer()


@router.message(StateFilter(ForceJoinStates.waiting_for_text))
async def receive_force_join_text(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not message.text:
        await message.answer("لطفاً متن را به صورت پیام متنی ارسال کن.")
        return
    new_text = message.text.strip()
    if not new_text:
        await message.answer("متن نمی‌تواند خالی باشد.")
        return
    await set_setting("force_join_text", new_text)
    await state.clear()
    await message.answer("✅ متن پیام عضویت اجباری با موفقیت ذخیره شد.")
