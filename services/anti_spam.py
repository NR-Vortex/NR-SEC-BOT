import asyncio
import logging
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from aiogram.exceptions import TelegramAPIError
from aiogram.types import ChatPermissions, Message
from database.db import (
    get_group_moderation_settings, add_group_warning, get_group_warning_settings,
    add_group_ban, add_group_mute,
    add_security_log,
)

logger = logging.getLogger(__name__)

FLOOD_LIMIT = 7
FLOOD_WINDOW = 5
FLOOD_MUTE_SECONDS = 60
SPAM_REPEAT_LIMIT = 3
SPAM_WINDOW = 30

user_messages = defaultdict(deque)
user_texts = defaultdict(deque)
user_locks = {}


def normalize_message(text: str) -> str:
    text = text.lower().strip().replace("ي", "ی").replace("ك", "ک")
    return re.sub(r"\s+", " ", text)


def get_user_lock(chat_id: int, user_id: int):
    key = (chat_id, user_id)
    if key not in user_locks:
        user_locks[key] = asyncio.Lock()
    return user_locks[key]


async def mute_user(message: Message, seconds: int) -> bool:
    try:
        await message.bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=message.from_user.id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=datetime.now(timezone.utc) + timedelta(seconds=seconds),
        )
        return True
    except TelegramAPIError:
        logger.exception("Failed to mute user %s in chat %s", message.from_user.id, message.chat.id)
        return False


def detect_link(text: str) -> bool:
    return bool(re.search(r"(?:https?://|www\.|t\.me/|telegram\.me/|discord\.gg/)[^\s]+", text, re.I))


def detect_ad(text: str) -> bool:
    return bool(re.search(r"(?:تبلیغ|عضو\s*شو|فروش|خرید|درآمد|promo|join\s+us|channel)", text, re.I))


async def apply_punishment(message: Message, punishment: str, seconds: int = 60):
    await add_security_log(message.chat.id, message.from_user.id, message.from_user.username,
                           message.from_user.full_name, "anti_spam", punishment)
    if punishment == "delete":
        return
    if punishment == "warning":
        count = await add_group_warning(message.chat.id, message.from_user.id, message.from_user.id)
        settings = await get_group_warning_settings(message.chat.id)
        if count >= settings["warning_limit"]:
            punishment = settings["action"]
        else:
            return
    if punishment == "ban":
        await add_group_ban(message.chat.id, message.from_user.id, message.from_user.id, "ضداسپم")
        await message.bot.ban_chat_member(message.chat.id, message.from_user.id, revoke_messages=True)
    elif punishment == "mute":
        expires = await add_group_mute(message.chat.id, message.from_user.id, message.from_user.id, seconds)
        await mute_user(message, max(1, expires - int(time.time())))


async def check_anti_spam(message: Message) -> bool:
    if not message.from_user:
        return False
    key = (message.chat.id, message.from_user.id)
    now = time.monotonic()
    settings = await get_group_moderation_settings(message.chat.id)
    async with get_user_lock(*key):
        messages = user_messages[key]
        messages.append(now)
        while messages and now - messages[0] > settings["flood_window"]:
            messages.popleft()
        if settings["flood_enabled"] and len(messages) > settings["flood_limit"]:
            try:
                await message.delete()
            except TelegramAPIError:
                logger.exception("Could not delete flood message")
            flood_punishment = settings.get("flood_punishment", "mute")
            punished = await mute_user(message, settings["flood_mute_seconds"]) if flood_punishment == "mute" else True
            if flood_punishment != "mute":
                await apply_punishment(message, flood_punishment, settings["flood_mute_seconds"])
            if punished:
                try:
                    await message.bot.send_message(message.chat.id, f"🔇 به دلیل ارسال پیام‌های متوالی، برای {settings['flood_mute_seconds']} ثانیه سکوت شدید.")
                except TelegramAPIError:
                    logger.exception("Could not send flood notice")
            messages.clear()
            user_texts[key].clear()
            return True

        content = (message.text or message.caption or "").strip()
        if not settings["spam_enabled"] or not content:
            return False
        normalized = normalize_message(content)
        if settings.get("link_enabled", True) and detect_link(normalized):
            try:
                await message.delete()
            except TelegramAPIError:
                logger.exception("Could not delete link spam")
            await apply_punishment(message, settings.get("link_punishment", "delete"), settings["flood_mute_seconds"])
            return True
        if settings.get("ads_enabled", True) and detect_ad(normalized):
            try:
                await message.delete()
            except TelegramAPIError:
                logger.exception("Could not delete advertisement spam")
            await apply_punishment(message, settings.get("ads_punishment", "delete"), settings["flood_mute_seconds"])
            return True
        history = user_texts[key]
        history.append((now, normalized))
        while history and now - history[0][0] > settings["spam_window"]:
            history.popleft()
        if sum(old == normalized for _, old in history) >= settings["spam_repeat_limit"]:
            try:
                await message.delete()
            except TelegramAPIError:
                logger.exception("Could not delete repeated spam message")
            await apply_punishment(message, settings.get("repeat_punishment", "delete"), settings["flood_mute_seconds"])
            history.clear()
            return True
    return False
