import re
from datetime import datetime, timedelta, timezone

from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message, ChatPermissions

from config.settings import OWNER_ID
from database.db import (
    add_group_word_filter, remove_group_word_filter, get_group_word_filters,
    clear_group_word_filters, get_group_owners, get_group_moderator,
    get_group_vips, has_group_moderator_permission, add_group_warning,
    get_group_warning_settings, add_group_ban, add_group_mute,
    add_security_log,
)

router = Router()
PUNISHMENTS = {"delete": "حذف", "warning": "اخطار", "mute": "سکوت", "ban": "بن"}


async def can_manage_filters(message: Message) -> bool:
    uid, cid = message.from_user.id, message.chat.id
    if uid == OWNER_ID or any(int(x["user_id"]) == uid for x in await get_group_owners(cid)):
        return True
    try:
        if (await message.bot.get_chat_member(cid, uid)).status in {"creator", "administrator"}:
            return True
    except Exception:
        pass
    moderator = await get_group_moderator(cid, uid)
    return bool(moderator and await has_group_moderator_permission(cid, uid, "manage_filters"))


def normalize(text):
    return " ".join(text.casefold().replace("ي", "ی").replace("ك", "ک").split())


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.regexp(r"^فیلتر(?:\s+(اخطار|سکوت|بن))?\s+.+$"))
async def add_filter_command(message: Message):
    if not message.from_user or not await can_manage_filters(message):
        return
    parts = message.text.split(maxsplit=2)
    punishment = {"اخطار": "warning", "سکوت": "mute", "بن": "ban"}.get(parts[1], "delete") if len(parts) == 3 else "delete"
    word = parts[2] if len(parts) == 3 else parts[1]
    await add_group_word_filter(message.chat.id, word, punishment, message.from_user.id)
    await message.reply(f"✅ کلمه «{word}» با مجازات {PUNISHMENTS[punishment]} فیلتر شد.")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.regexp(r"^حذف فیلتر\s+.+$"))
async def remove_filter_command(message: Message):
    if not message.from_user or not await can_manage_filters(message):
        return
    word = message.text.split(None, 2)[2]
    await remove_group_word_filter(message.chat.id, word)
    await message.reply(f"✅ فیلتر «{word}» حذف شد.")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "لیست فیلتر")
async def list_filters_command(message: Message):
    if not message.from_user or not await can_manage_filters(message):
        return
    rows = await get_group_word_filters(message.chat.id)
    if not rows:
        await message.reply("📋 فیلتر فعالی ثبت نشده است."); return
    await message.reply("📋 فهرست فیلترها:\n\n" + "\n".join(f"• {x['word']} — {PUNISHMENTS.get(x['punishment'], x['punishment'])}" for x in rows))


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "پاکسازی فیلتر")
async def clear_filters_command(message: Message):
    if not message.from_user or not await can_manage_filters(message):
        return
    await clear_group_word_filters(message.chat.id)
    await message.reply("✅ فهرست فیلترهای گروه پاکسازی شد.")


async def is_exempt_from_filter(message: Message) -> bool:
    try:
        if (await message.bot.get_chat_member(message.chat.id, message.from_user.id)).status in {"creator", "administrator"}:
            return True
    except Exception:
        pass
    return any(int(x["user_id"]) == message.from_user.id for x in await get_group_owners(message.chat.id))


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
async def enforce_word_filters(message: Message):
    if not message.from_user or await is_exempt_from_filter(message):
        return
    content = normalize(message.text or message.caption or "")
    if not content:
        return
    rows = await get_group_word_filters(message.chat.id)
    matched = next((x for x in rows if re.search(r"(?<!\w)" + re.escape(normalize(x["word"])) + r"(?!\w)", content)), None)
    if not matched:
        return
    try:
        await message.delete()
    except Exception:
        pass
    uid, cid, punishment = message.from_user.id, message.chat.id, matched["punishment"]
    await add_security_log(cid, uid, message.from_user.username, message.from_user.full_name, "word_filter", punishment)
    if punishment == "warning":
        count = await add_group_warning(cid, uid, message.from_user.id)
        settings = await get_group_warning_settings(cid)
        if count >= settings["warning_limit"]:
            punishment = settings["action"]
    if punishment == "ban":
        await add_group_ban(cid, uid, message.from_user.id, "فیلتر کلمات")
        await message.bot.ban_chat_member(cid, uid, revoke_messages=True)
    elif punishment == "mute":
        seconds = 3600
        expires = await add_group_mute(cid, uid, message.from_user.id, seconds)
        await message.bot.restrict_chat_member(cid, uid, permissions=ChatPermissions(can_send_messages=False), until_date=datetime.fromtimestamp(expires, tz=timezone.utc))
