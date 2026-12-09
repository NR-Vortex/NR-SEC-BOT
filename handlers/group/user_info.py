from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from aiogram import Router, F, Bot
from aiogram.types import Message, ChatMemberUpdated

from config.settings import OWNER_ID
from database.db import (
    is_admin_user, get_group_owners, get_group_moderators, get_group_vips,
    get_group_warning_count, get_group_user_stats, get_group_user_rank,
    set_group_user_joined,
)

router = Router()
TEHRAN_TZ = ZoneInfo("Asia/Tehran")


def format_datetime(timestamp):
    if not timestamp:
        return "ثبت نشده"
    return datetime.fromtimestamp(int(timestamp), tz=TEHRAN_TZ).strftime("%Y/%m/%d - %H:%M")


async def can_view_user_info(user_id, chat_id):
    if user_id == OWNER_ID or await is_admin_user(user_id):
        return True
    return user_id in {int(x["user_id"]) for x in await get_group_owners(chat_id)}


async def get_user_role(chat_id, user_id, bot: Bot):
    if user_id in {int(x["user_id"]) for x in await get_group_owners(chat_id)}:
        return "👑 مالک داخلی"
    if user_id in {int(x["user_id"]) for x in await get_group_moderators(chat_id)}:
        return "🛡 مدیر داخلی"
    if user_id in {int(x["user_id"]) for x in await get_group_vips(chat_id)}:
        return "⭐ ویژه"
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        if member.status == "creator":
            return "👑 سازنده اصلی گروه"
        if member.status == "administrator":
            return "🛡 مدیر تلگرامی"
    except Exception:
        pass
    return "👤 کاربر عادی"


@router.chat_member(F.chat.type.in_({"group", "supergroup"}))
async def track_group_join(update: ChatMemberUpdated):
    old = update.old_chat_member.status
    new = update.new_chat_member.status
    if old in {"left", "kicked"} and new in {"member", "administrator"}:
        user = update.new_chat_member.user
        if not user.is_bot:
            await set_group_user_joined(update.chat.id, user.id, user.username, user.full_name)


@router.message(F.chat.type.in_({"group", "supergroup"}), F.text.in_({"آیدی", "ایدی"}))
async def show_user_info(message: Message, bot: Bot):
    if not message.from_user or not await can_view_user_info(message.from_user.id, message.chat.id):
        return
    if not message.reply_to_message:
        await message.reply("برای مشاهده اطلاعات، روی پیام کاربر ریپلای کن و دستور آیدی را بفرست.")
        return
    target = message.reply_to_message.from_user
    if not target or target.is_bot:
        await message.reply("اطلاعات این کاربر قابل دریافت نیست.")
        return
    stats = await get_group_user_stats(message.chat.id, target.id)
    warnings = await get_group_warning_count(message.chat.id, target.id)
    rank = await get_group_user_rank(message.chat.id, target.id)
    full_name = " ".join(x for x in (target.first_name, target.last_name) if x)
    username = f"@{escape(target.username)}" if target.username else "ندارد"
    text = (
        "👤 <b>پروفایل کاربر</b>\n\n"
        f"📝 <b>نام:</b> {escape(full_name or 'بدون نام')}\n"
        f"🔗 <b>آیدی:</b> {username}\n"
        f" <b>آیدی عددی:</b> <code>{target.id}</code>\n"
        f"🎭 <b>نوع کاربر:</b> {await get_user_role(message.chat.id, target.id, bot)}\n"
        f"🏆 <b>رتبه گروه:</b> {f'رتبه {rank}' if rank is not None else 'هنوز رتبه‌ای ثبت نشده'}\n\n"
        "📊 <b>آمار گروه</b>\n"
        f"⚠️ <b>تعداد اخطارها:</b> {warnings}\n"
        f"💬 <b>تعداد پیام‌ها:</b> {(stats or {}).get('message_count', 0):,}\n"
        f"📅 <b>تاریخ و ساعت عضویت:</b> {format_datetime((stats or {}).get('joined_at'))}\n"
        "🎙 <b>مدت حضور در ویس‌چت:</b> قابل اندازه‌گیری نیست"
    )
    await message.reply(text, parse_mode="HTML")
