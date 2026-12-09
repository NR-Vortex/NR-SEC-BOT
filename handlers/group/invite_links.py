import logging
from datetime import datetime, timedelta, timezone

from aiogram import Router, F, Bot
from aiogram.enums import ChatType
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from config.settings import OWNER_ID
from database.db import (
    get_group_moderator, save_group_invite_link, get_group_invite_links,
    get_group_invite_link, mark_group_invite_link_revoked,
)

router = Router()
logger = logging.getLogger(__name__)


async def can_manage_invite_links(chat_id: int, user_id: int, bot: Bot) -> bool:
    if user_id == OWNER_ID:
        return True
    try:
        if (await bot.get_chat_member(chat_id, user_id)).status == "creator":
            return True
    except Exception:
        return False
    moderator = await get_group_moderator(chat_id, user_id)
    return bool(moderator and moderator.get("permissions", {}).get("manage_invite_links", False))


def invite_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="♾ لینک دائمی", callback_data="invite:create:permanent")],
        [InlineKeyboardButton(text="📅 لینک یک‌روزه", callback_data="invite:create:day"), InlineKeyboardButton(text="📅 لینک هفت‌روزه", callback_data="invite:create:week")],
        [InlineKeyboardButton(text="👥 لینک ۱۰۰ نفره", callback_data="invite:create:100"), InlineKeyboardButton(text="✅ درخواست عضویت", callback_data="invite:create:request")],
        [InlineKeyboardButton(text="📋 فهرست لینک‌ها", callback_data="invite:list")],
    ])


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "لینک")
async def open_invite_panel(message: Message):
    if not message.from_user or not await can_manage_invite_links(message.chat.id, message.from_user.id, message.bot):
        return
    await message.reply("🔗 مدیریت لینک‌های دعوت\n\nنوع لینک را انتخاب کنید:", reply_markup=invite_keyboard())


async def create_invite(callback: CallbackQuery, kind: str):
    chat_id = callback.message.chat.id
    user = callback.from_user
    if not await can_manage_invite_links(chat_id, user.id, callback.bot):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    expire = None
    limit = None
    join_request = False
    label = "دائمی"
    if kind == "day": expire, label = datetime.now(timezone.utc) + timedelta(days=1), "یک‌روزه"
    elif kind == "week": expire, label = datetime.now(timezone.utc) + timedelta(days=7), "هفت‌روزه"
    elif kind == "100": limit, label = 100, "۱۰۰ نفره"
    elif kind == "request": join_request, label = True, "درخواست عضویت"
    try:
        invite = await callback.bot.create_chat_invite_link(
            chat_id=chat_id, name=label, expire_date=expire,
            member_limit=limit, creates_join_request=join_request)
        await save_group_invite_link(chat_id, invite.invite_link, label, kind,
                                     user.id, user.full_name,
                                     int(expire.timestamp()) if expire else None,
                                     limit, join_request)
        await callback.message.edit_text(f"✅ لینک {label} ساخته شد:\n\n{invite.invite_link}", reply_markup=invite_keyboard())
        await callback.answer("لینک ساخته شد.")
    except Exception:
        logger.exception("Could not create invite link for %s", chat_id)
        await callback.answer("ساخت لینک ناموفق بود؛ مجوز دعوت اعضا را بررسی کنید.", show_alert=True)


@router.callback_query(F.data.startswith("invite:create:"))
async def create_invite_callback(callback: CallbackQuery):
    await create_invite(callback, callback.data.split(":", 2)[2])


@router.callback_query(F.data == "invite:list")
async def list_invites(callback: CallbackQuery):
    if not await can_manage_invite_links(callback.message.chat.id, callback.from_user.id, callback.bot):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True); return
    links = await get_group_invite_links(callback.message.chat.id)
    if not links:
        await callback.message.edit_text("📋 لینک فعالی ثبت نشده است.", reply_markup=invite_keyboard()); await callback.answer(); return
    lines, buttons = ["📋 لینک‌های فعال گروه:\n"], []
    for item in links:
        lines.append(f"🆔 {item['id']} | {item['link_name']}\n{item['invite_link']}")
        buttons.append([InlineKeyboardButton(text=f"❌ لغو {item['link_name']} #{item['id']}", callback_data=f"invite:revoke:{item['id']}")])
    buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="invite:home")])
    await callback.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)); await callback.answer()


@router.callback_query(F.data.startswith("invite:revoke:"))
async def revoke_invite(callback: CallbackQuery):
    if not await can_manage_invite_links(callback.message.chat.id, callback.from_user.id, callback.bot):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True); return
    link_id = int(callback.data.rsplit(":", 1)[1])
    item = await get_group_invite_link(link_id)
    if not item or item["chat_id"] != callback.message.chat.id or item["is_revoked"]:
        await callback.answer("لینک پیدا نشد.", show_alert=True); return
    try:
        await callback.bot.revoke_chat_invite_link(callback.message.chat.id, item["invite_link"])
        await mark_group_invite_link_revoked(link_id)
        await callback.answer("لینک لغو شد.")
        await list_invites(callback)
    except Exception:
        logger.exception("Could not revoke invite link")
        await callback.answer("لغو لینک ناموفق بود.", show_alert=True)


@router.callback_query(F.data == "invite:home")
async def invite_home(callback: CallbackQuery):
    await callback.message.edit_text("🔗 مدیریت لینک‌های دعوت\n\nنوع لینک را انتخاب کنید:", reply_markup=invite_keyboard())
    await callback.answer()
