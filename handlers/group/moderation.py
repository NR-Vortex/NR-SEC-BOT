import logging
import re
import time
from datetime import datetime, timedelta, timezone

from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message
from aiogram.types import ChatPermissions

from config.settings import OWNER_ID
from database.db import (
    get_group_owners,
    get_group_moderator,
    get_group_vips,
    has_group_moderator_permission,
    add_group_warning, get_group_warning_count, remove_one_group_warning,
    get_group_warning_settings, add_group_ban, add_group_mute,
    remove_group_mute, get_group_mutes,
)

router = Router()
logger = logging.getLogger(__name__)


async def has_ban_permission(message: Message) -> bool:
    user_id = message.from_user.id
    chat_id = message.chat.id
    if user_id == OWNER_ID:
        return True
    if any(int(item["user_id"]) == user_id for item in await get_group_vips(chat_id)):
        return False
    try:
        status = (await message.bot.get_chat_member(chat_id, user_id)).status
        if status in {"creator", "administrator"}:
            return True
    except Exception:
        pass
    if any(int(item["user_id"]) == user_id for item in await get_group_owners(chat_id)):
        return True
    moderator = await get_group_moderator(chat_id, user_id)
    return bool(moderator and await has_group_moderator_permission(chat_id, user_id, "ban_members"))


async def has_warning_permission(message: Message) -> bool:
    user_id, chat_id = message.from_user.id, message.chat.id
    if user_id == OWNER_ID:
        return True
    if any(int(x["user_id"]) == user_id for x in await get_group_vips(chat_id)):
        return False
    try:
        if (await message.bot.get_chat_member(chat_id, user_id)).status in {"creator", "administrator"}:
            return True
    except Exception:
        pass
    if any(int(x["user_id"]) == user_id for x in await get_group_owners(chat_id)):
        return True
    moderator = await get_group_moderator(chat_id, user_id)
    return bool(moderator and await has_group_moderator_permission(chat_id, user_id, "warn_members"))


async def has_mute_permission(message: Message) -> bool:
    user_id, chat_id = message.from_user.id, message.chat.id
    if user_id == OWNER_ID or any(int(x["user_id"]) == user_id for x in await get_group_owners(chat_id)):
        return True
    if any(int(x["user_id"]) == user_id for x in await get_group_vips(chat_id)):
        return False
    try:
        if (await message.bot.get_chat_member(chat_id, user_id)).status in {"creator", "administrator"}:
            return True
    except Exception:
        pass
    moderator = await get_group_moderator(chat_id, user_id)
    return bool(moderator and await has_group_moderator_permission(chat_id, user_id, "mute_members"))


async def has_kick_permission(message: Message) -> bool:
    user_id, chat_id = message.from_user.id, message.chat.id
    if user_id == OWNER_ID or any(int(x["user_id"]) == user_id for x in await get_group_owners(chat_id)):
        return True
    if any(int(x["user_id"]) == user_id for x in await get_group_vips(chat_id)):
        return False
    try:
        if (await message.bot.get_chat_member(chat_id, user_id)).status in {"creator", "administrator"}:
            return True
    except Exception:
        pass
    moderator = await get_group_moderator(chat_id, user_id)
    return bool(moderator and await has_group_moderator_permission(chat_id, user_id, "kick_members"))


def parse_mute_duration(text: str):
    match = re.search(r"(\d+)\s*(دقیقه|ساعت|روز|هفته|m|h|d|w)", text.lower())
    if not match:
        return None
    amount = int(match.group(1))
    unit = {"دقیقه": 60, "m": 60, "ساعت": 3600, "h": 3600,
            "روز": 86400, "d": 86400, "هفته": 604800, "w": 604800}[match.group(2)]
    return amount * unit if amount > 0 else None


async def warning_target(message: Message):
    target = message.reply_to_message.from_user if message.reply_to_message else None
    if not target or target.is_bot or target.id == message.from_user.id:
        return None
    try:
        status = (await message.bot.get_chat_member(message.chat.id, target.id)).status
        if status in {"creator", "administrator"}:
            return None
    except Exception:
        pass
    return target


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text.regexp(r"^بن$"),
    F.reply_to_message,
)
async def ban_by_reply(message: Message):
    if not message.from_user or not await has_ban_permission(message):
        return
    target = message.reply_to_message.from_user
    if not target:
        await message.reply("❌ کاربر قابل شناسایی نیست."); return
    if target.is_bot or target.id == message.from_user.id:
        await message.reply("❌ این کاربر قابل بن کردن نیست."); return
    try:
        target_status = (await message.bot.get_chat_member(message.chat.id, target.id)).status
        if target_status in {"creator", "administrator"}:
            await message.reply("❌ امکان بن کردن مالک یا مدیر رسمی گروه وجود ندارد."); return
    except Exception:
        pass
    try:
        await message.bot.ban_chat_member(message.chat.id, target.id, revoke_messages=True)
        try:
            await message.delete()
        except Exception:
            pass
        logger.info("User banned: chat=%s target=%s by=%s", message.chat.id, target.id, message.from_user.id)
    except Exception:
        logger.exception("Ban operation failed")
        await message.reply("❌ بن کردن انجام نشد؛ دسترسی Ban Users ربات را بررسی کنید.")


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text.regexp(r"^حذف بن$"),
    F.reply_to_message,
)
async def unban_by_reply(message: Message):
    if not message.from_user or not await has_ban_permission(message):
        return

    target = message.reply_to_message.from_user
    if not target:
        await message.reply("❌ کاربر قابل شناسایی نیست.")
        return
    if target.is_bot or target.id == message.from_user.id:
        await message.reply("❌ این کاربر قابل آزادسازی نیست.")
        return

    try:
        target_status = (await message.bot.get_chat_member(message.chat.id, target.id)).status
        if target_status in {"creator", "administrator"}:
            await message.reply("❌ مدیران رسمی نیاز به حذف بن ندارند.")
            return
    except Exception:
        pass

    try:
        await message.bot.unban_chat_member(
            chat_id=message.chat.id,
            user_id=target.id,
            only_if_banned=True,
        )
        try:
            await message.delete()
        except Exception:
            pass
        logger.info("User unbanned: chat=%s target=%s by=%s", message.chat.id, target.id, message.from_user.id)
    except Exception:
        logger.exception("Unban operation failed")
        await message.reply("❌ حذف بن انجام نشد؛ دسترسی Ban Users ربات را بررسی کنید.")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.regexp(r"^اخطار$"), F.reply_to_message)
async def warn_by_reply(message: Message):
    if not message.from_user or not await has_warning_permission(message):
        return
    target = await warning_target(message)
    if not target:
        await message.reply("❌ کاربر قابل اخطار نیست."); return
    count = await add_group_warning(message.chat.id, target.id, message.from_user.id)
    settings = await get_group_warning_settings(message.chat.id)
    text = f"⚠️ یک اخطار برای {target.full_name} ثبت شد.\nتعداد اخطار: {count} از {settings['warning_limit']}"
    if count >= settings["warning_limit"]:
        if settings["action"] == "ban":
            await add_group_ban(message.chat.id, target.id, message.from_user.id, "رسیدن به سقف اخطار")
            await message.bot.ban_chat_member(message.chat.id, target.id, revoke_messages=True)
            text += "\n⛔ کاربر به‌دلیل رسیدن به سقف اخطار بن شد."
        else:
            await add_group_mute(message.chat.id, target.id, message.from_user.id, 3600)
            text += "\n🔇 کاربر به‌دلیل رسیدن به سقف اخطار، یک ساعت سکوت شد."
    await message.reply(text)


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.regexp(r"^حذف اخطار$"), F.reply_to_message)
async def remove_warning_by_reply(message: Message):
    if not message.from_user or not await has_warning_permission(message):
        return
    target = await warning_target(message)
    if not target:
        await message.reply("❌ کاربر قابل شناسایی نیست."); return
    before = await get_group_warning_count(message.chat.id, target.id)
    if before:
        await remove_one_group_warning(message.chat.id, target.id)
    await message.reply(f"✅ یک اخطار حذف شد.\nتعداد فعلی: {max(0, before - 1)}")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.regexp(r"^اخطارها$"), F.reply_to_message)
async def show_warnings_by_reply(message: Message):
    if not message.from_user or not await has_warning_permission(message):
        return
    target = await warning_target(message)
    if not target:
        await message.reply("❌ کاربر قابل شناسایی نیست."); return
    count = await get_group_warning_count(message.chat.id, target.id)
    await message.reply(f"⚠️ تعداد اخطارهای {target.full_name}: {count}")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.regexp(r"^سکوت(?:\s+.+)?$"), F.reply_to_message)
async def mute_by_reply(message: Message):
    if not message.from_user or not await has_mute_permission(message):
        return
    target = await warning_target(message)
    if not target:
        await message.reply("❌ کاربر قابل سکوت نیست."); return
    duration = parse_mute_duration(message.text or "")
    if duration is None:
        await message.reply("مدت سکوت را مشخص کن؛ مثال: سکوت ۳۰ دقیقه"); return
    try:
        expires = await add_group_mute(message.chat.id, target.id, message.from_user.id, duration)
        await message.bot.restrict_chat_member(
            message.chat.id, target.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=datetime.fromtimestamp(expires, tz=timezone.utc),
        )
        await message.reply(f"🔇 کاربر {target.full_name} برای {duration // 60} دقیقه سکوت شد.")
    except Exception:
        logger.exception("Mute operation failed")
        await message.reply("❌ سکوت کاربر انجام نشد؛ دسترسی Restrict Members را بررسی کنید.")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "حذف سکوت", F.reply_to_message)
async def unmute_by_reply(message: Message):
    if not message.from_user or not await has_mute_permission(message):
        return
    target = await warning_target(message)
    if not target:
        await message.reply("❌ کاربر قابل شناسایی نیست."); return
    try:
        await message.bot.restrict_chat_member(
            message.chat.id, target.id,
            permissions=ChatPermissions(can_send_messages=True, can_send_audios=True,
                                        can_send_documents=True, can_send_photos=True,
                                        can_send_videos=True, can_send_video_notes=True,
                                        can_send_voice_notes=True, can_send_polls=True,
                                        can_send_other_messages=True, can_add_web_page_previews=True),
        )
        await remove_group_mute(message.chat.id, target.id)
        await message.reply(f"🔊 سکوت {target.full_name} برداشته شد.")
    except Exception:
        logger.exception("Unmute operation failed")
        await message.reply("❌ حذف سکوت انجام نشد؛ دسترسی Restrict Members را بررسی کنید.")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "اخراج", F.reply_to_message)
async def kick_by_reply(message: Message):
    if not message.from_user or not await has_kick_permission(message):
        return
    target = await warning_target(message)
    if not target:
        await message.reply("❌ کاربر قابل اخراج نیست.")
        return
    try:
        await message.bot.ban_chat_member(message.chat.id, target.id, revoke_messages=False)
        await message.bot.unban_chat_member(message.chat.id, target.id, only_if_banned=True)
        try:
            await message.delete()
        except Exception:
            pass
    except Exception:
        logger.exception("Kick operation failed")
        await message.reply("❌ اخراج کاربر انجام نشد؛ دسترسی Ban Users را بررسی کنید.")
