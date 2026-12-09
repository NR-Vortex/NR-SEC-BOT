from datetime import datetime, timedelta, timezone

from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message, CallbackQuery, ChatPermissions

from config.settings import OWNER_ID
from database.db import (
    get_group_owners, get_group_moderator, get_group_vips,
    has_group_moderator_permission, add_group_warning,
    get_group_warning_count, remove_one_group_warning, add_group_ban,
    add_group_mute, remove_group_mute,
)

router = Router()
PERMISSIONS = {"mute": "mute_members", "ban": "ban_members", "kick": "kick_members", "warn": "warn_members", "unwarn": "warn_members"}


def user_keyboard(chat_id, user_id):
    rows = [
        [("🔇 سکوت", "mute"), ("🔊 حذف سکوت", "unmute")],
        [("🔨 بن", "ban"), ("✅ حذف بن", "unban")],
        [("⚠️ اخطار", "warn"), ("🗑 حذف اخطار", "unwarn")],
        [("🚪 اخراج", "kick")],
    ]
    return {"inline_keyboard": [[{"text": t, "callback_data": f"um:{a}:{chat_id}:{user_id}"} for t, a in row] for row in rows]}


async def can_manage(bot, chat_id, user_id, action=None):
    if user_id == OWNER_ID or any(int(x["user_id"]) == user_id for x in await get_group_owners(chat_id)):
        return True
    if any(int(x["user_id"]) == user_id for x in await get_group_vips(chat_id)):
        return False
    try:
        if (await bot.get_chat_member(chat_id, user_id)).status in {"creator", "administrator"}:
            return True
    except Exception:
        pass
    moderator = await get_group_moderator(chat_id, user_id)
    return bool(moderator and (not action or await has_group_moderator_permission(chat_id, user_id, PERMISSIONS.get(action, action))))


async def protected(bot, chat_id, user_id):
    try:
        return (await bot.get_chat_member(chat_id, user_id)).status in {"creator", "administrator"}
    except Exception:
        pass
    return any(int(item["user_id"]) == int(user_id) for item in await get_group_owners(chat_id))


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.casefold() == "مدیریت کاربر")
async def open_user_management(message: Message):
    if not message.reply_to_message:
        await message.reply("برای مدیریت کاربر، روی پیام او ریپلای کن و بنویس: مدیریت کاربر"); return
    target = message.reply_to_message.from_user
    if not target or target.is_bot or target.id == message.from_user.id:
        await message.reply("❌ این کاربر قابل مدیریت نیست."); return
    if not await can_manage(message.bot, message.chat.id, message.from_user.id):
        await message.reply("⛔ اجازه مدیریت کاربران را نداری."); return
    if await protected(message.bot, message.chat.id, target.id):
        await message.reply("⛔ این کاربر مالک یا مدیر رسمی گروه است."); return
    await message.reply(f"👤 مدیریت کاربر\n\nنام: {target.full_name}\nآیدی: {target.id}\n\nعملیات موردنظر را انتخاب کن:", reply_markup=user_keyboard(message.chat.id, target.id))


@router.callback_query(F.data.startswith("um:"))
async def user_management_action(callback: CallbackQuery):
    try:
        _, action, chat_id, user_id = callback.data.split(":")
        chat_id, user_id = int(chat_id), int(user_id)
    except (ValueError, AttributeError):
        await callback.answer("اطلاعات نامعتبر است.", show_alert=True); return
    if not await can_manage(callback.bot, chat_id, callback.from_user.id, action):
        await callback.answer("⛔ مجوز انجام این عملیات را ندارید.", show_alert=True); return
    if await protected(callback.bot, chat_id, user_id):
        await callback.answer("این کاربر مالک یا مدیر رسمی گروه است.", show_alert=True); return
    try:
        if action == "mute":
            expires = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
            await add_group_mute(chat_id, user_id, callback.from_user.id, 3600)
            await callback.bot.restrict_chat_member(chat_id, user_id, ChatPermissions(can_send_messages=False), until_date=datetime.fromtimestamp(expires, timezone.utc))
            result = "✅ کاربر با موفقیت به مدت یک ساعت سکوت شد."
        elif action == "unmute":
            await callback.bot.restrict_chat_member(chat_id, user_id, ChatPermissions(can_send_messages=True, can_send_audios=True, can_send_documents=True, can_send_photos=True, can_send_videos=True, can_send_video_notes=True, can_send_voice_notes=True, can_send_polls=True, can_send_other_messages=True, can_add_web_page_previews=True))
            await remove_group_mute(chat_id, user_id); result = "✅ کاربر با موفقیت از سکوت خارج شد."
        elif action == "ban":
            await callback.bot.ban_chat_member(chat_id, user_id, revoke_messages=True); await add_group_ban(chat_id, user_id, callback.from_user.id, "پنل مدیریت کاربر"); result = "✅ کاربر با موفقیت بن شد."
        elif action == "unban":
            await callback.bot.unban_chat_member(chat_id, user_id, only_if_banned=True); result = "✅ کاربر با موفقیت از بن خارج شد."
        elif action == "kick":
            await callback.bot.ban_chat_member(chat_id, user_id); await callback.bot.unban_chat_member(chat_id, user_id, only_if_banned=True); result = "✅ کاربر با موفقیت اخراج شد."
        elif action == "warn":
            count = await add_group_warning(chat_id, user_id, callback.from_user.id); result = f"✅ اخطار کاربر با موفقیت ثبت شد.\nتعداد اخطار: {count}"
        elif action == "unwarn":
            count = await get_group_warning_count(chat_id, user_id)
            if count: await remove_one_group_warning(chat_id, user_id)
            result = f"✅ اخطار کاربر با موفقیت حذف شد.\nتعداد فعلی: {max(0, count - 1)}"
        else:
            await callback.answer("عملیات ناشناخته است.", show_alert=True); return
        await callback.answer("انجام شد.")
        await callback.message.edit_text(f"👤 مدیریت کاربر\n🆔 آیدی: {user_id}\n\n{result}", reply_markup=user_keyboard(chat_id, user_id))
    except Exception:
        await callback.answer("❌ عملیات انجام نشد؛ دسترسی ربات را بررسی کنید.", show_alert=True)
