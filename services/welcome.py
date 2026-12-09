import asyncio
import logging
import random
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.types import User, Chat

from database.db import get_group_welcome_settings

logger = logging.getLogger(__name__)
AUTO_EMOJIS = ["👋", "🌹", "🎉", "✨", "💐", "🥳"]


async def render_welcome_text(template: str, user: User, chat: Chat, bot: Bot, rules: str = "") -> str:
    first_name = escape(user.first_name or "")
    last_name = escape(user.last_name or "")
    username = f"@{escape(user.username)}" if user.username else "ندارد"
    mention = f'<a href="tg://user?id={user.id}">{first_name}</a>'
    group_link = ""
    try:
        group_link = f"https://t.me/{chat.username}" if chat.username else await bot.export_chat_invite_link(chat.id)
    except Exception:
        pass
    now = datetime.now(ZoneInfo("Asia/Tehran"))
    emoji = random.choice(AUTO_EMOJIS)
    replacements = {
        "!mention": mention, "منشن_کاربر": mention,
        "!firstname": first_name, "نام_کاربر": first_name,
        "!lastname": last_name, "فامیل_کاربر": last_name,
        "!username": username, "آیدی_کاربر": username,
        "!userid": str(user.id), "آیدی_عددی_کاربر": str(user.id),
        "!grouplink": escape(group_link), "لینک_گروه": escape(group_link),
        "!grouprules": escape(rules or "قوانینی ثبت نشده است."), "قوانین_گروه": escape(rules or "قوانینی ثبت نشده است."),
        "!groupname": escape(chat.title or ""), "نام_گروه": escape(chat.title or ""),
        "!date": now.strftime("%Y/%m/%d"), "زمان_تاریخ": now.strftime("%Y/%m/%d"),
        "!time": now.strftime("%H:%M"), "زمان_ساعت": now.strftime("%H:%M"),
        "!emoji": emoji, "ایموجی_خودکار": emoji,
    }
    for key in sorted(replacements, key=len, reverse=True):
        template = template.replace(key, replacements[key])
    return template


async def send_welcome(bot: Bot, chat_id: int, user: User, chat: Chat):
    settings = await get_group_welcome_settings(chat_id)
    if not settings.get("is_enabled"):
        return
    await asyncio.sleep(int(settings.get("delay_seconds") or 0))
    text = await render_welcome_text(settings.get("welcome_text") or "", user, chat, bot, settings.get("group_rules") or "")
    media_type, file_id = settings.get("media_type"), settings.get("media_file_id")
    try:
        if not media_type or not file_id:
            await bot.send_message(chat_id, text, parse_mode="HTML", disable_web_page_preview=True)
        elif media_type == "photo":
            await bot.send_photo(chat_id, file_id, caption=text, parse_mode="HTML")
        elif media_type == "video":
            await bot.send_video(chat_id, file_id, caption=text, parse_mode="HTML")
        elif media_type == "audio":
            await bot.send_audio(chat_id, file_id, caption=text, parse_mode="HTML")
        elif media_type == "voice":
            await bot.send_voice(chat_id, file_id, caption=text, parse_mode="HTML")
        elif media_type == "animation":
            await bot.send_animation(chat_id, file_id, caption=text, parse_mode="HTML")
        else:
            await (bot.send_sticker(chat_id, file_id) if media_type == "sticker" else bot.send_video_note(chat_id, file_id))
            if text:
                await bot.send_message(chat_id, text, parse_mode="HTML")
    except Exception:
        logger.exception("Welcome message failed for chat %s", chat_id)
