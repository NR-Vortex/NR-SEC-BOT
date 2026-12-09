from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message

from config.settings import OWNER_ID
from database.db import add_vip_member, remove_vip_member, is_vip_member, is_admin_user

router = Router()

async def can_manage_vip(user_id: int) -> bool:
    return user_id == OWNER_ID or await is_admin_user(user_id)

async def get_target_user(message: Message):
    target = message.reply_to_message.from_user if message.reply_to_message else None
    return target if target and not target.is_bot else None

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "ویژه", F.reply_to_message)
async def add_vip_handler(message: Message):
    if not message.from_user:
        return
    if not await can_manage_vip(message.from_user.id):
        await message.reply("⛔ شما اجازه مدیریت اعضای ویژه را ندارید.")
        return
    target = await get_target_user(message)
    if not target:
        await message.reply("❌ کاربر موردنظر قابل شناسایی نیست.")
        return
    if await is_vip_member(target.id):
        await message.reply("⭐ این کاربر از قبل عضو ویژه است.")
        return
    await add_vip_member(target.id, message.from_user.id)
    await message.reply(f"⭐ کاربر {target.full_name} با موفقیت ویژه شد.")

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "حذف ویژه", F.reply_to_message)
async def remove_vip_handler(message: Message):
    if not message.from_user:
        return
    if not await can_manage_vip(message.from_user.id):
        await message.reply("⛔ شما اجازه مدیریت اعضای ویژه را ندارید.")
        return
    target = await get_target_user(message)
    if not target:
        await message.reply("❌ کاربر موردنظر قابل شناسایی نیست.")
        return
    if not await is_vip_member(target.id):
        await message.reply("این کاربر عضو ویژه نیست.")
        return
    await remove_vip_member(target.id)
    await message.reply(f"⭐ عضویت ویژه {target.full_name} حذف شد.")
