import re
import time
import logging

from aiogram import Router, F, Bot
from aiogram.enums import ChatType
from aiogram.types import Message
from database.db import add_group_owner, remove_group_owner, get_group_owners, add_group_vip, remove_group_vip, get_group_vips

router = Router()
logger = logging.getLogger(__name__)

def parse_duration(text):
    match = re.search(r"(\d+)\s*(دقیقه|ساعت|روز|هفته|m|h|d|w)?", text.lower())
    if not match:
        return None
    amount, unit = int(match.group(1)), match.group(2) or "دقیقه"
    units = {"دقیقه": 60, "m": 60, "ساعت": 3600, "h": 3600, "روز": 86400, "d": 86400, "هفته": 604800, "w": 604800}
    return amount * units[unit] if amount > 0 and unit in units else None

async def is_group_creator(message, bot):
    if not message.from_user:
        return False
    try:
        return (await bot.get_chat_member(message.chat.id, message.from_user.id)).status == "creator"
    except Exception:
        logger.exception("Could not verify group creator")
        return False

async def resolve_target(message):
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user
    for part in (message.text or "").split()[::-1]:
        if part.isdigit():
            return int(part)
    for entity in message.entities or []:
        if entity.type == "text_mention" and entity.user:
            return entity.user
    return None

def target_id(target):
    return target if isinstance(target, int) else target.id

def target_name(target):
    if isinstance(target, int):
        return str(target)
    return f"@{target.username}" if target.username else target.full_name

async def role_target(message, bot):
    if not await is_group_creator(message, bot):
        await message.reply("فقط سازنده اصلی گروه اجازه مدیریت مقام‌ها را دارد.")
        return None
    target = await resolve_target(message)
    if not target:
        await message.reply("روی پیام کاربر ریپلای کن یا شناسه عددی او را وارد کن.")
        return None
    return target

async def role_duration(text):
    if "موقت" not in text:
        return None
    duration = parse_duration(text.split("موقت", 1)[1])
    return duration

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.startswith("تنظیم مالک"))
async def set_group_owner(message: Message, bot: Bot):
    target = await role_target(message, bot)
    if not target:
        return
    duration = await role_duration(message.text)
    if "موقت" in message.text and not duration:
        await message.reply("مدت نامعتبر است؛ مثال: تنظیم مالک موقت 30 دقیقه")
        return
    await add_group_owner(message.chat.id, target_id(target), message.from_user.id, duration)
    await message.reply(
        f"› کاربر ( {target_name(target)} )\n\n"
        "›› با موفقیت به عنوان مالک اضافه شد!"
    )

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.startswith("حذف مالک"))
async def remove_owner(message: Message, bot: Bot):
    target = await role_target(message, bot)
    if target:
        await remove_group_owner(message.chat.id, target_id(target))
        await message.reply(
            f"› کاربر ( {target_name(target)} )\n\n"
            "›› از لیست مالکین داخلی حذف شد."
        )

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "لیست مالکین")
async def list_owners(message: Message):
    owners = await get_group_owners(message.chat.id)
    await message.reply("لیست مالکین داخلی خالی است." if not owners else "لیست مالکین داخلی:\n\n" + "\n".join(f"• {x['user_id']} | {'موقت' if x['expires_at'] else 'دائمی'}" for x in owners))

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "پاکسازی لیست مالکین")
async def clear_owners(message: Message, bot: Bot):
    if not await is_group_creator(message, bot):
        await message.reply("فقط سازنده گروه اجازه این کار را دارد.")
        return
    for owner in await get_group_owners(message.chat.id):
        await remove_group_owner(message.chat.id, owner["user_id"])
    await message.reply("✅ لیست مالکین داخلی پاکسازی شد.")

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.startswith("تنظیم ویژه"))
async def set_group_vip(message: Message, bot: Bot):
    target = await role_target(message, bot)
    if not target:
        return
    duration = await role_duration(message.text)
    if "موقت" in message.text and not duration:
        await message.reply("مدت نامعتبر است؛ مثال: تنظیم ویژه موقت 2 d")
        return
    await add_group_vip(message.chat.id, target_id(target), message.from_user.id, duration)
    await message.reply(
        f"› کاربر ( {target_name(target)} )\n\n"
        "›› با موفقیت به عنوان ویژه اضافه شد!"
    )

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.startswith("حذف ویژه"))
async def remove_vip(message: Message, bot: Bot):
    target = await role_target(message, bot)
    if target:
        await remove_group_vip(message.chat.id, target_id(target))
        await message.reply(
            f"› کاربر ( {target_name(target)} )\n\n"
            "›› از لیست ویژه‌ها حذف شد."
        )

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "لیست ویژه")
async def list_vips(message: Message):
    vips = await get_group_vips(message.chat.id)
    await message.reply("لیست VIP خالی است." if not vips else "لیست VIP گروه:\n\n" + "\n".join(f"• {x['user_id']} | {'موقت' if x['expires_at'] else 'دائمی'}" for x in vips))

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "پاکسازی لیست ویژه")
async def clear_vips(message: Message, bot: Bot):
    if not await is_group_creator(message, bot):
        await message.reply("فقط سازنده گروه اجازه این کار را دارد.")
        return
    for vip in await get_group_vips(message.chat.id):
        await remove_group_vip(message.chat.id, vip["user_id"])
    await message.reply("✅ لیست VIP گروه پاکسازی شد.")
