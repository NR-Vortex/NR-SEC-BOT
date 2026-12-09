
import logging
import re

from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message

from database.db import set_group_lock, get_group_locks, get_group_owners, get_group_moderators, get_group_vips, has_group_moderator_permission
from services.anti_spam import check_anti_spam

router = Router()
logger = logging.getLogger(__name__)

LOCK_ALIASES = {
    "link": ["لینک", "لینک ها", "لینک‌ها"],
    "username": ["یوزرنیم", "یوزر", "منشن"],
    "hashtag": ["هشتگ"],
    "photo": ["عکس", "تصویر"],
    "video": ["فیلم", "ویدیو", "ویدئو"],
    "audio": ["آهنگ", "موزیک", "صدا", "فایل صوتی"],
    "sticker": ["استیکر"],
    "animated_sticker": ["استیکر متحرک"],
    "gif": ["گیف"],
    "voice": ["ویس", "صدای ضبط شده"],
    "video_note": ["ویدیومسیج", "ویدیو مسیج"],
    "game": ["بازی"],
    "animated_emoji": ["ایموجی متحرک", "ایموجی سفارشی"],
    "poll": ["نظرسنجی"],
    "persian": ["فارسی", "متن فارسی"],
    "text": ["متن", "پیام متنی"],
    "contact": ["مخاطب", "شماره تلفن"],
    "forward": ["فوروارد", "پیام فورواردی"],
    "spoiler": ["اسپویلر", "محتوای مخفی"],
}

LOCK_TITLES = {
    key: aliases[0]
    for key, aliases in LOCK_ALIASES.items()
}


def normalize(text: str) -> str:
    text = text.strip().lower()
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("\u200c", " ")
    return " ".join(text.split())


NORMALIZED_ALIASES = {
    key: {normalize(alias) for alias in aliases}
    for key, aliases in LOCK_ALIASES.items()
}


def parse_lock_command(text: str):
    match = re.match(
        r"^(قفل|بازکردن|باز کردن)\s+(.+)$",
        normalize(text)
    )

    if not match:
        return None

    command = match.group(1)
    target = normalize(match.group(2))

    enabled = command == "قفل"

    # پشتیبانی از «بازکردن قفل لینک»
    if not enabled and target.startswith("قفل "):
        target = target[5:].strip()

    for key, aliases in NORMALIZED_ALIASES.items():
        if target in aliases:
            return key, enabled

    return None


async def get_member_status(message: Message):
    if not message.from_user:
        return None

    try:
        member = await message.bot.get_chat_member(
            message.chat.id,
            message.from_user.id
        )
        return member.status

    except Exception:
        logger.exception(
            "Could not check member status in chat %s",
            message.chat.id
        )
        return None


async def manage_group_locks(message: Message):
    status = await get_member_status(message)

    if status not in {"creator", "administrator"}:
        if not message.from_user or not await has_group_moderator_permission(message.chat.id, message.from_user.id, "manage_locks"):
            return await message.reply("شما اجازه مدیریت قفل‌ها را ندارید.")

    parsed = parse_lock_command(message.text or "")

    if not parsed:
        await message.reply(
            "❌ نوع قفل شناخته نشد."
        )
        return

    lock_key, enabled = parsed

    try:
        await set_group_lock(
            message.chat.id,
            lock_key,
            enabled
        )

        result = "فعال شد 🔒" if enabled else "غیرفعال شد 🔓"

        await message.reply(
            f"✅ قفل {LOCK_TITLES[lock_key]} برای این گروه {result}."
        )

    except Exception:
        logger.exception(
            "Could not update lock %s in chat %s",
            lock_key,
            message.chat.id
        )

        await message.reply(
            "❌ هنگام تغییر وضعیت قفل خطایی رخ داد."
        )


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text.regexp(r"^(قفل|بازکردن|باز کردن)\s+.+$")
)
async def lock_command_handler(message: Message):
    await manage_group_locks(message)


def message_lock_keys(message: Message) -> set:
    keys = set()

    entities = (
        (message.entities or [])
        + (message.caption_entities or [])
    )

    for entity in entities:

        if entity.type in {"url", "text_link"}:
            keys.add("link")

        elif entity.type in {"mention", "text_mention"}:
            keys.add("username")

        elif entity.type == "hashtag":
            keys.add("hashtag")

        elif entity.type == "custom_emoji":
            keys.add("animated_emoji")

        elif entity.type == "spoiler":
            keys.add("spoiler")

    content = message.text or message.caption or ""

    # تشخیص لینک‌های تلگرام
    if re.search(
        r"(?:https?://)?(?:www\.)?t\.me/[^\s]+",
        content,
        re.IGNORECASE
    ):
        keys.add("link")
        keys.add("username")

    # تشخیص رسانه
    if message.photo:
        keys.add("photo")

    if message.video:
        keys.add("video")

    if message.audio or message.document and (
        message.document.mime_type or ""
    ).startswith("audio/"):
        keys.add("audio")

    if message.sticker:
        # قفل عمومی استیکر شامل استیکرهای متحرک هم می‌شود.
        keys.add("sticker")

        if message.sticker.is_animated or message.sticker.is_video:
            keys.add("animated_sticker")

    if message.animation:
        keys.add("gif")

    if message.voice:
        keys.add("voice")

    if message.video_note:
        keys.add("video_note")

    if message.game:
        keys.add("game")

    if message.poll:
        keys.add("poll")

    if message.contact:
        keys.add("contact")

    if message.forward_origin:
        keys.add("forward")

    # تشخیص متن فارسی
    persian_letters = (
        "اآبپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیئء"
    )

    if any(char in persian_letters for char in content):
        keys.add("persian")

    if message.text or message.caption:
        keys.add("text")

    return keys


async def enforce_group_locks(message: Message):
    if not message.from_user:
        return

    status = await get_member_status(message)

    # اگر بررسی دسترسی ناموفق بود، پیام را حذف نکن.
    if status is None:
        return

    # مالک و مدیران گروه مستثنا هستند.
    if status in {"creator", "administrator"}:
        return

    try:
        chat_id = message.chat.id
        user_id = message.from_user.id
        owner_ids = {int(item["user_id"]) for item in await get_group_owners(chat_id)}
        moderators = await get_group_moderators(chat_id)
        moderator_ids = {int(item["user_id"]) for item in moderators}
        vip_ids = {int(item["user_id"]) for item in await get_group_vips(chat_id)}
        if user_id in owner_ids or user_id in vip_ids:
            return
        if user_id in moderator_ids and await has_group_moderator_permission(chat_id, user_id, "manage_locks"):
            return

        if await check_anti_spam(message):
            return

        locks = await get_group_locks(message.chat.id)

        if not locks:
            return

        detected_keys = message_lock_keys(message)

        blocked_keys = [
            key
            for key in detected_keys
            if locks.get(key, False)
        ]

        if not blocked_keys:
            return

        await message.delete()

        logger.info(
            "Locked message deleted: chat=%s user=%s locks=%s",
            message.chat.id,
            message.from_user.id,
            blocked_keys
        )

    except Exception:
        logger.exception(
            "Could not enforce group locks in chat %s",
            message.chat.id
        )


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP})
)
async def enforce_group_locks_handler(message: Message):
    await enforce_group_locks(message)
