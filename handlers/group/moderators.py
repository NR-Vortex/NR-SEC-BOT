import re
import time
import logging

from aiogram import Router, F, Bot
from aiogram.enums import ChatType
from aiogram.types import Message
from database.db import add_group_moderator, remove_group_moderator, get_group_moderators

router = Router()
logger = logging.getLogger(__name__)

def parse_duration(text):
    match = re.search(r"(\d+)\s*(دقیقه|ساعت|روز|هفته|m|h|d|w)", text.lower())
    if not match:
        return None
    amount, unit = int(match.group(1)), match.group(2)
    units = {"دقیقه": 60, "m": 60, "ساعت": 3600, "h": 3600, "روز": 86400, "d": 86400, "هفته": 604800, "w": 604800}
    return amount * units[unit] if amount > 0 else None

async def is_group_creator(message, bot):
    if not message.from_user:
        return False
    try:
        return (await bot.get_chat_member(message.chat.id, message.from_user.id)).status == "creator"
    except Exception:
        logger.exception("Creator verification failed")
        return False

async def resolve_target(message):
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user
    for entity in message.entities or []:
        if entity.type == "text_mention" and entity.user:
            return entity.user
    for part in reversed((message.text or "").split()):
        if part.isdigit():
            return int(part)
    return None

def target_id(target):
    return target if isinstance(target, int) else target.id

def target_name(target):
    if isinstance(target, int):
        return str(target)
    return target.full_name or (f"@{target.username}" if target.username else str(target.id))

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.startswith("تنظیم مدیر"))
async def set_moderator(message: Message, bot: Bot):
    if not await is_group_creator(message, bot):
        await message.reply("فقط سازنده گروه اجازه تعیین مدیر داخلی را دارد.")
        return
    target = await resolve_target(message)
    if not target:
        await message.reply("روی پیام کاربر ریپلای کن و دستور را ارسال کن.")
        return
    duration = None
    if "موقت" in message.text:
        duration = parse_duration(message.text.split("موقت", 1)[1])
        if not duration:
            await message.reply("مدت نامعتبر است؛ مثال: تنظیم مدیر موقت 30 دقیقه")
            return
    user_id = target_id(target)
    try:
        await add_group_moderator(message.chat.id, user_id, message.from_user.id, duration)
        await message.reply(
            f"› کاربر ( {target_name(target)} )\n\n"
            "›› با موفقیت به عنوان ادمین اضافه شد!"
        )
    except Exception:
        logger.exception("Adding moderator failed")
        await message.reply("❌ خطا در ثبت مدیر.")

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.startswith("حذف مدیر"))
async def delete_moderator(message: Message, bot: Bot):
    if not await is_group_creator(message, bot):
        await message.reply("فقط سازنده گروه اجازه حذف مدیر را دارد.")
        return
    target = await resolve_target(message)
    if not target:
        await message.reply("روی پیام مدیر ریپلای کن.")
        return
    await remove_group_moderator(message.chat.id, target_id(target))
    await message.reply(
        f"› کاربر ( {target_name(target)} )\n\n"
        "›› از لیست مدیران ربات حذف شد."
    )

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "لیست مدیران")
async def list_moderators(message: Message):
    moderators = await get_group_moderators(message.chat.id)
    if not moderators:
        await message.reply("هنوز مدیری ثبت نشده است.")
        return
    lines = ["لیست مدیران داخلی گروه:\n"]
    for item in moderators:
        remaining = max(0, int(item["expires_at"]) - int(time.time())) if item.get("expires_at") else None
        lines.append(f"• شناسه: {item['user_id']}\n  وضعیت: {'موقت | ' + str(remaining // 60) + ' دقیقه باقی‌مانده' if remaining is not None else 'دائمی'}")
    await message.reply("\n".join(lines))

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "پاکسازی لیست مدیران")
async def clear_moderators(message: Message, bot: Bot):
    if not await is_group_creator(message, bot):
        await message.reply("فقط سازنده گروه اجازه پاکسازی لیست مدیران را دارد.")
        return
    for item in await get_group_moderators(message.chat.id):
        await remove_group_moderator(message.chat.id, item["user_id"])
    await message.reply("✅ لیست مدیران داخلی پاکسازی شد.")
