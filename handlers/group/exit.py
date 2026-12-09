import asyncio
import logging
from datetime import datetime, timezone

from aiogram import Router, F
from aiogram.types import ChatMemberUpdated, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.exceptions import TelegramAPIError

from database.db import (
    get_setting, get_group_subscription, create_group_trial,
    get_group_trial, get_expired_group_trials, mark_group_trial_expired,
)

router = Router()
logger = logging.getLogger(__name__)
OWNER_ID = 8904994102
MIN_GROUP_MEMBERS = 50

BUY_MESSAGE = (
    "⛔ مهلت اشتراک آزمایشی این گروه به پایان رسیده است.\n\n"
    "برای فعال‌سازی مجدد ربات و استفاده از امکانات آن، "
    "لطفاً جهت خرید اشتراک با مالک ربات ارتباط بگیرید."
)


def subscription_is_active(subscription):
    if not subscription or not subscription.get("is_active"):
        return False
    try:
        expiry = datetime.fromisoformat(subscription["expires_at"])
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        return expiry > datetime.now(timezone.utc)
    except (ValueError, TypeError, KeyError):
        logger.exception("Invalid subscription expiry")
        return False


def owner_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="💳 خرید اشتراک", url=f"tg://user?id={OWNER_ID}")
    ]])


@router.my_chat_member(F.chat.type.in_({"group", "supergroup"}))
async def check_group_members(update: ChatMemberUpdated, bot):
    bot_info = await bot.get_me()
    if update.new_chat_member.user.id != bot_info.id:
        return
    if update.old_chat_member.status not in {"left", "kicked"}:
        return
    if update.new_chat_member.status not in {"member", "administrator"}:
        return
    if await get_setting("group_exit_enabled") != "1":
        return

    chat_id = update.chat.id
    try:
        subscription = await get_group_subscription(chat_id)
        if subscription_is_active(subscription):
            return
    except Exception:
        logger.exception("Subscription check failed for group %s", chat_id)
        return

    trial = await get_group_trial(chat_id)
    if trial:
        expiry = datetime.fromisoformat(trial["expires_at"])
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if trial["status"] == "active" and expiry > datetime.now(timezone.utc):
            return
        try:
            await bot.send_message(chat_id, BUY_MESSAGE, reply_markup=owner_keyboard())
            await bot.leave_chat(chat_id=chat_id)
        except TelegramAPIError:
            logger.exception("Could not handle expired trial for %s", chat_id)
        return

    try:
        member_count = await bot.get_chat_member_count(chat_id=chat_id)
    except TelegramAPIError:
        logger.exception("Could not get member count for %s", chat_id)
        return

    if member_count >= MIN_GROUP_MEMBERS:
        return

    owner_id = None
    try:
        admins = await bot.get_chat_administrators(chat_id)
        creator = next((admin for admin in admins if admin.status == "creator"), None)
        owner_id = creator.user.id if creator else None
    except TelegramAPIError:
        logger.exception("Could not detect group owner for %s", chat_id)

    await create_group_trial(chat_id, owner_id)
    await bot.send_message(
        chat_id,
        "🎁 اشتراک آزمایشی ۳ روزه برای این گروه فعال شد.\n\n"
        "پس از پایان مهلت، برای ادامه استفاده باید اشتراک تهیه کنید.",
        reply_markup=owner_keyboard(),
    )


async def trial_expiration_worker(bot):
    while True:
        try:
            for trial in await get_expired_group_trials():
                chat_id = trial["chat_id"]
                await mark_group_trial_expired(chat_id)
                if subscription_is_active(await get_group_subscription(chat_id)):
                    continue
                try:
                    await bot.send_message(chat_id, BUY_MESSAGE, reply_markup=owner_keyboard())
                except TelegramAPIError:
                    logger.exception("Could not send expiration message to %s", chat_id)
                try:
                    await bot.leave_chat(chat_id=chat_id)
                except TelegramAPIError:
                    logger.exception("Could not leave expired group %s", chat_id)
        except Exception:
            logger.exception("Trial expiration worker error")
        await asyncio.sleep(60)
