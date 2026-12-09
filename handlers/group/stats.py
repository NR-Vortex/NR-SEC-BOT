from datetime import datetime
from zoneinfo import ZoneInfo

import jdatetime
from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config.settings import OWNER_ID
from database.db import (
    get_daily_group_summary, get_daily_member_event_counts,
    get_daily_member_inviter_stats, get_group_message_stats,
    get_group_user_stats,
)

router = Router()


def stats_report_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 انواع آمار دیگر", callback_data="gpanel:stats")],
        [InlineKeyboardButton(text="🔒 بستن پنل", callback_data="groupstats:close")],
    ])


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.casefold().in_({"آمار", "امار"}))
async def group_stats(message: Message):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return

    chat_id = message.chat.id
    rows = await get_group_message_stats(chat_id, days=1, limit=4)
    summary = await get_daily_group_summary(chat_id)
    events = await get_daily_member_event_counts(chat_id)
    inviters = await get_daily_member_inviter_stats(chat_id, limit=4)
    now = datetime.now(ZoneInfo("Asia/Tehran"))
    jalali = jdatetime.date.fromgregorian(date=now.date())
    weekdays = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
    months = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
    lines = ["✅ فعالیت های امروز :", "", f"▪️ {weekdays[now.weekday()]} {jalali.day} {months[jalali.month - 1]} {jalali.year}", f"▪️ ساعت : {now.strftime('%H:%M:%S')}", ""]
    labels = [("کل پیام ها", "messages"), ("پیام فورواردی", "forwarded"), ("فیلم", "video"), ("فیلم سلفی", "video_note"), ("آهنگ", "audio"), ("ویس", "voice"), ("عکس", "photo"), ("گیف", "animation"), ("استیکر", "sticker"), ("استیکر متحرک", "animated_sticker")]
    lines.extend(f"▪️ {label} : {summary.get(key, 0)}" for label, key in labels)
    lines.extend(["", "✅ فعال ترین اعضای گروه:", ""])
    medals = ["🥇 نفر اول", "🥈 نفر دوم", "🥉 نفر سوم", "🏅 نفر چهارم"]
    for index, row in enumerate(rows):
        profile = await get_group_user_stats(chat_id, row["user_id"])
        name = (profile or {}).get("full_name") or str(row["user_id"])
        lines.extend([f"{medals[index]} : {name}", f"└─ ( {row['messages']} پیام )", ""])
    lines.extend(["✅ کاربران برتر در افزودن عضو :", ""])
    if inviters:
        for index, row in enumerate(inviters):
            profile = await get_group_user_stats(chat_id, row["actor_id"])
            name = (profile or {}).get("full_name") or str(row["actor_id"])
            rank = medals[index] if index < len(medals) else f"🏅 نفر {index + 1}"
            lines.extend([f"{rank} : {name}", f"└─ ( {row['invites']} اد )", ""])
    else:
        lines.extend(["هنوز اطلاعاتی ثبت نشده است.", ""])
    joined_link, joined = events.get("joined_link", 0), events.get("joined", 0)
    lines.extend([f"▪️ اعضای وارد شده با لینک : {joined_link}", f"▪️ اعضای اد شده : {joined}", f"▪️ کل اعضای وارد شده : {joined_link + joined}", f"▪️ اعضای اخراج شده : {events.get('kicked', 0)}", f"▪️ اعضای سکوت شده : {events.get('muted', 0)}", f"▪️ اعضای لفت داده : {events.get('left', 0)}"])
    await message.reply("\n".join(lines), reply_markup=stats_report_keyboard())


@router.callback_query(F.data == "groupstats:close")
async def close_stats_report(callback: CallbackQuery):
    if not callback.from_user or callback.from_user.id != OWNER_ID:
        await callback.answer("⛔ فقط مالک ربات اجازه دارد.", show_alert=True)
        return
    if callback.message:
        await callback.message.edit_text("پنل بسته شد.")
    await callback.answer("پنل بسته شد")
