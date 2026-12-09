
from aiogram import Router, F
from aiogram.enums import ChatType, ChatMemberStatus
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from database.db import get_group_locks, set_group_lock, get_group_owners, get_group_moderator_permissions, set_group_moderator_permission, GROUP_MODERATOR_PERMISSIONS, get_group_moderation_settings, update_group_moderation_setting, get_security_logs, clear_security_logs, get_group_message_stats, get_group_user_stats
from config.settings import OWNER_ID
from database.db import get_admin_users, add_admin_user, remove_admin_user, get_admin_permissions, set_admin_permission, is_admin_user, save_admin_profile, get_admin_profiles, get_group_moderators, get_group_vips, get_group_member_permissions, set_group_member_permission, GROUP_PERMISSION_KEYS

router = Router()


async def can_view_stats(callback: CallbackQuery) -> bool:
    if not callback.message or not callback.from_user:
        return False
    try:
        member = await callback.bot.get_chat_member(callback.message.chat.id, callback.from_user.id)
        return member.status in {ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR}
    except Exception:
        return False


def antispam_keyboard(settings):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"ضدفلود: {'🟢 روشن' if settings['flood_enabled'] else '🔴 خاموش'}", callback_data="gpanel:antispam:flood_enabled")],
        [InlineKeyboardButton(text=f"ضدتکرار: {'🟢 روشن' if settings['spam_enabled'] else '🔴 خاموش'}", callback_data="gpanel:antispam:spam_enabled")],
        [InlineKeyboardButton(text=f"لینک: {'🟢 روشن' if settings.get('link_enabled', 1) else '🔴 خاموش'}", callback_data="gpanel:antispam:link_enabled")],
        [InlineKeyboardButton(text=f"تبلیغات: {'🟢 روشن' if settings.get('ads_enabled', 1) else '🔴 خاموش'}", callback_data="gpanel:antispam:ads_enabled")],
        [InlineKeyboardButton(text="📋 گزارش امنیتی", callback_data="gpanel:security_logs")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:home")],
    ])


# -----------------------------
# دسته‌بندی قفل‌ها
# -----------------------------

LOCK_CATEGORIES = {
    "page1": {
        "title": "🔐 پنل قفل‌ها ← بخش اول",
        "locks": {
            "link": "لینک",
            "username": "یوزرنیم",
            "hashtag": "هشتگ",
            "persian": "نوشتار",
            "forward": "فوروارد",
            "spoiler": "هویت مخفی",
            "game": "بازی",
            "animated_emoji": "ایموجی",
            "text": "متن",
        }
    },
    "page2": {
        "title": "🔐 پنل قفل‌ها ← بخش دوم",
        "locks": {
            "photo": "عکس",
            "video": "فیلم",
            "audio": "آهنگ",
            "document": "فایل",
            "gif": "گیف",
            "sticker": "استیکر",
            "contact": "مخاطب",
            "animated_sticker": "استیکر متحرک",
            "voice": "ویس",
            "video_note": "فیلم سلفی",
        }
    },
    "page3": {
        "title": "🔐 پنل قفل‌ها ← بخش سوم",
        "locks": {
            "poll": "نظرسنجی",
        }
    },
}


HOME_TEXT = """
لطفاً بخش مورد نظر را انتخاب کنید:
"""

ADMIN_PERMISSION_LABELS = {
    "bot_settings": "⚙️ تنظیمات ربات", "support_menu": "📩 پشتیبانی",
    "finance_menu": "💰 امور مالی", "ai_menu": "🤖 هوش مصنوعی",
    "products_menu": "📦 محصولات", "users_menu": "👥 کاربران",
    "group_access_menu": "🔐 دسترسی گروه‌ها",
}


# -----------------------------
# بررسی دسترسی مدیر
# -----------------------------

async def is_admin(chat_id, user_id, bot):
    try:
        member = await bot.get_chat_member(
            chat_id,
            user_id
        )

        return member.status in {
            "creator",
            "administrator"
        }

    except Exception:
        return False


# -----------------------------
# صفحه اصلی پنل
# -----------------------------

def home_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="قفل‌ها",
                    callback_data="gpanel:locks"
                )
            ],
            [
                InlineKeyboardButton(
                    text="مدیرها",
                    callback_data="gpanel:roles"
                )
            ],
            [
                InlineKeyboardButton(
                    text="تنظیمات پیشرفته",
                    callback_data="gpanel:advanced"
                )
            ],
            [
                InlineKeyboardButton(
                    text="لیست‌ها",
                    callback_data="gpanel:lists"
                )
            ],
            [
                InlineKeyboardButton(
                    text="بستن پنل",
                    callback_data="gpanel:close"
                )
            ]
        ]
    )


def lists_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 آمار", callback_data="gpanel:stats")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:home")],
    ])


def activity_stats_keyboard():
    labels = [
        ("📈 آمار روزانه فعالیت‌ها", "stats_daily"),
        ("👥 ۳۰ نفر برتر فعالیت", "stats_top_daily"),
        ("⭐ فعالیت روزانه مقام‌داران", "stats_roles"),
        ("🪂 ۳۰ نفر برتر افزودن عضو", "stats_invites"),
        ("📅 آمار هفتگی فعالیت کاربران", "stats_weekly"),
        ("🗓️ آمار برترین‌های هفتگی", "stats_top_weekly"),
        ("🌐 آمار کل فعالیت کاربران", "stats_total"),
        ("📝 تنظیم ارسال آمار خودکار", "stats_auto"),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text, callback_data=f"gpanel:{key}")] for text, key in labels
    ] + [[InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:lists")]])


# -----------------------------
# صفحه دسته‌بندی قفل‌ها
# -----------------------------

def categories_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="صفحه اول ◀", callback_data="gpanel:category:page1")],
            [InlineKeyboardButton(text="صفحه دوم ◀", callback_data="gpanel:category:page2")],
            [InlineKeyboardButton(text="صفحه سوم ◀", callback_data="gpanel:category:page3")],
            [InlineKeyboardButton(text="◀ بازگشت", callback_data="gpanel:home")],
        ]
    )


# -----------------------------
# ساخت صفحه قفل‌های هر دسته
# -----------------------------

async def build_lock_keyboard(chat_id, category):

    category_data = LOCK_CATEGORIES.get(category)

    if not category_data:
        return None

    locks = await get_group_locks(chat_id)

    buttons = []

    for key, title in category_data["locks"].items():

        enabled = locks.get(key, False)

        status = "🟢 " if enabled else ""

        buttons.append(
            InlineKeyboardButton(
                text=f"{status}{title}{' ✓' if enabled else ''}",
                callback_data=f"gpanel:toggle:{key}"
            )
        )

    rows = [
        buttons[index:index + 2]
        for index in range(0, len(buttons), 2)
    ]

    page_number = int(category[-1])
    navigation = []
    if page_number > 1:
        navigation.append(InlineKeyboardButton(text="◀ صفحه قبل", callback_data=f"gpanel:category:page{page_number - 1}"))
    if page_number < 3:
        navigation.append(InlineKeyboardButton(text="صفحه بعد ▶", callback_data=f"gpanel:category:page{page_number + 1}"))
    if navigation:
        rows.append(navigation)

    rows.append([
        InlineKeyboardButton(
            text="🔙 بازگشت به تنظیمات اصلی",
            callback_data="gpanel:home"
        )
    ])

    return InlineKeyboardMarkup(
        inline_keyboard=rows
    )


async def show_category(callback, category):

    category_data = LOCK_CATEGORIES.get(category)

    if not category_data:
        await callback.answer(
            "دسته‌بندی نامعتبر است.",
            show_alert=True
        )
        return

    keyboard = await build_lock_keyboard(
        callback.message.chat.id,
        category
    )

    locks = await get_group_locks(
        callback.message.chat.id
    )

    active_count = sum(
        1
        for key in category_data["locks"]
        if locks.get(key, False)
    )

    total_count = len(category_data["locks"])

    text = (
        f"{category_data['title']}\n\n"
        "🔒 فعال | 🔓 غیرفعال\n\n"
        f"قفل‌های فعال: {active_count} از {total_count}\n\n"
        "برای تغییر وضعیت هر قفل روی دکمه آن بزنید."
    )

    await callback.message.edit_text(
        text,
        reply_markup=keyboard
    )


def admins_keyboard(admins):
    rows = []
    for admin in admins:
        user_id = admin["user_id"]
        full_name = admin["full_name"] or f"کاربر {user_id}"
        username = admin["username"]
        title = f"👤 {full_name} (@{username})" if username else f"👤 {full_name}"
        rows.append([InlineKeyboardButton(text=title[:60], callback_data=f"gpanel:admin:{user_id}")])
    rows.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show_admins(callback):
    admins = await get_admin_profiles()
    await callback.message.edit_text(
        "👥 مدیریت ادمین‌های ربات\n\n"
        f"تعداد ادمین‌ها: {len(admins)}\n\n"
        "روی نام هر ادمین بزن تا دسترسی‌هایش را مدیریت کنی.\n\n"
        "➕ افزودن: روی پیام کاربر ریپلای کن و «افزودن ادمین» بنویس.\n"
        "➖ حذف: روی پیام کاربر ریپلای کن و «حذف ادمین» بنویس.",
        reply_markup=admins_keyboard(admins),
    )


async def show_admin_permissions(callback, user_id):
    if not await is_admin_user(user_id):
        await callback.answer("ادمین پیدا نشد.", show_alert=True)
        return
    enabled = await get_admin_permissions(user_id)
    rows = []
    for key, title in ADMIN_PERMISSION_LABELS.items():
        mark = "✅" if key in enabled else "⬜"
        rows.append([InlineKeyboardButton(text=f"{mark} {title}", callback_data=f"gpanel:adminperm:{user_id}:{key}")])
    rows.append([InlineKeyboardButton(text="🗑 حذف ادمین", callback_data=f"gpanel:adminremove:{user_id}")])
    rows.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:admins")])
    await callback.message.edit_text(f"👤 دسترسی‌های ادمین {user_id}\n\nبرای تغییر هر مورد روی آن بزن:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


# -----------------------------
# بازکردن پنل در گروه
# -----------------------------

def roles_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👑 مالکین", callback_data="gpanel:rolelist:owners")],
        [InlineKeyboardButton(text="🛡 مدیران", callback_data="gpanel:rolelist:moderators")],
        [InlineKeyboardButton(text="⭐ ویژه‌ها", callback_data="gpanel:rolelist:vips")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:home")],
    ])

async def is_group_creator(chat_id, user_id, bot):
    try:
        return (await bot.get_chat_member(chat_id, user_id)).status == "creator"
    except Exception:
        return False

async def is_internal_owner(chat_id, user_id):
    return any(int(item["user_id"]) == int(user_id) for item in await get_group_owners(chat_id))

async def can_open_group_panel(chat_id, user_id, bot):
    return await is_group_creator(chat_id, user_id, bot) or await is_internal_owner(chat_id, user_id)

async def show_roles(callback):
    moderators = await get_group_moderators(callback.message.chat.id)
    vips = await get_group_vips(callback.message.chat.id)
    await callback.message.edit_text(
        "👥 مدیریت مقام‌های گروه\n\n"
        "├ مالکین : 1\n"
        f"├ مدیران : {len(moderators)}\n"
        f"├ ویژه‌ها : {len(vips)}\n\n"
        "برای مشاهده اعضای هر بخش، دکمه مربوطه را انتخاب کنید.",
        reply_markup=roles_keyboard(),
    )

async def show_role_list(callback, role):
    chat_id = callback.message.chat.id
    entries = []
    if role == "owners":
        try:
            entries = [{"user_id": m.user.id, "name": m.user.full_name} for m in await callback.bot.get_chat_administrators(chat_id) if m.status == "creator"]
        except Exception:
            entries = []
    elif role == "moderators":
        entries = await get_group_moderators(chat_id)
    elif role == "vips":
        entries = await get_group_vips(chat_id)
    rows = []
    for item in entries:
        user_id = item["user_id"]
        name = item.get("name") or f"کاربر {user_id}"
        if "name" not in item:
            try:
                name = (await callback.bot.get_chat_member(chat_id, user_id)).user.full_name
            except Exception:
                pass
        rows.append([InlineKeyboardButton(text=f"👤 {name}"[:60], callback_data=f"gpanel:member:{role}:{user_id}")])
    rows.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:roles")])
    await callback.message.edit_text(f"فهرست {role}\n\nتعداد: {len(entries)}", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

async def show_member_permissions(callback, role, user_id):
    if role == "owners":
        await callback.answer("مالک گروه قابل تغییر نیست.", show_alert=True)
        return
    if role == "moderators":
        permissions = await get_group_moderator_permissions(callback.message.chat.id, user_id)
        labels = GROUP_MODERATOR_PERMISSIONS
    else:
        permissions = await get_group_member_permissions(callback.message.chat.id, user_id)
        labels = GROUP_PERMISSION_KEYS
    rows = [[InlineKeyboardButton(text=f"{'✅' if permissions.get(key, False) else '⬜'} {title}", callback_data=f"gpanel:memberperm:{role}:{user_id}:{key}")] for key, title in labels.items()]
    rows.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"gpanel:rolelist:{role}")])
    await callback.message.edit_text(f"🔐 مجوزهای کاربر {user_id}", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@router.message(
    F.chat.type.in_({
        ChatType.GROUP,
        ChatType.SUPERGROUP
    }),
    F.text.in_({"پنل", "panel"})
)
async def open_group_panel(message: Message):

    if not message.from_user:
        return

    if not await can_open_group_panel(message.chat.id, message.from_user.id, message.bot):
        return

    await message.reply(
        HOME_TEXT.strip(),
        reply_markup=home_keyboard()
    )


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "افزودن ادمین", F.reply_to_message)
async def add_admin_handler(message: Message):
    if not message.from_user or message.from_user.id != OWNER_ID:
        await message.reply("⛔ فقط مالک اصلی ربات اجازه افزودن ادمین دارد.")
        return
    target = message.reply_to_message.from_user
    if not target or target.is_bot or target.id == OWNER_ID:
        await message.reply("❌ کاربر موردنظر قابل شناسایی نیست.")
        return
    if await is_admin_user(target.id):
        await message.reply("این کاربر از قبل ادمین است.")
        return
    await add_admin_user(target.id)
    await save_admin_profile(target.id, target.full_name, target.username)
    await message.reply(f"✅ کاربر {target.full_name} به ادمین‌های ربات اضافه شد.\nشناسه: {target.id}")


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "حذف ادمین", F.reply_to_message)
async def remove_admin_handler(message: Message):
    if not message.from_user or message.from_user.id != OWNER_ID:
        await message.reply("⛔ فقط مالک اصلی ربات اجازه حذف ادمین دارد.")
        return
    target = message.reply_to_message.from_user
    if not target or target.id == OWNER_ID:
        await message.reply("❌ کاربر موردنظر قابل شناسایی نیست.")
        return
    await remove_admin_user(target.id)
    await message.reply(f"✅ عضویت ادمینی {target.full_name} حذف شد.")


# -----------------------------
# مدیریت دکمه‌های پنل
# -----------------------------

@router.callback_query(
    F.data.startswith("gpanel:")
)
async def group_panel_callbacks(
    callback: CallbackQuery
):

    message = callback.message

    if (
        not message
        or message.chat.type not in {
            ChatType.GROUP,
            ChatType.SUPERGROUP
        }
    ):
        await callback.answer(
            "این پنل فقط در گروه قابل استفاده است.",
            show_alert=True
        )
        return

    parts = callback.data.split(":")
    action = parts[1]

    stats_actions = {
        "stats", "stats_daily", "stats_top_daily", "stats_roles", "stats_invites",
        "stats_weekly", "stats_top_weekly", "stats_total", "stats_auto",
    }
    if action in stats_actions and not await can_view_stats(callback):
        await callback.answer("⛔ فقط مدیران و مالک گروه اجازه مشاهده آمار را دارند.", show_alert=True)
        return
    if action in {"admins", "admin", "adminperm", "adminremove"}:
        allowed = callback.from_user.id == OWNER_ID
    else:
        allowed = await can_open_group_panel(message.chat.id, callback.from_user.id, callback.bot)
    if not allowed:
        await callback.answer(
            "⛔ فقط مدیران گروه اجازه استفاده از پنل را دارند.",
            show_alert=True
        )
        return

    # صفحه اصلی
    if action == "roles":
        if not await is_group_creator(message.chat.id, callback.from_user.id, callback.bot):
            await callback.answer("فقط مالک گروه اجازه مدیریت مقام‌ها را دارد.", show_alert=True)
            return
        await show_roles(callback)
        await callback.answer()
        return

    if action == "rolelist" and len(parts) == 3:
        if not await is_group_creator(message.chat.id, callback.from_user.id, callback.bot):
            await callback.answer("فقط مالک گروه اجازه مدیریت مقام‌ها را دارد.", show_alert=True)
            return
        await show_role_list(callback, parts[2])
        await callback.answer()
        return

    if action == "member" and len(parts) == 4:
        if not await is_group_creator(message.chat.id, callback.from_user.id, callback.bot):
            await callback.answer("فقط مالک گروه اجازه مدیریت مقام‌ها را دارد.", show_alert=True)
            return
        await show_member_permissions(callback, parts[2], int(parts[3]))
        await callback.answer()
        return

    if action == "memberperm" and len(parts) == 5:
        if not await can_open_group_panel(message.chat.id, callback.from_user.id, callback.bot):
            await callback.answer("فقط مالک گروه اجازه مدیریت مقام‌ها را دارد.", show_alert=True)
            return
        role, user_id, key = parts[2], int(parts[3]), parts[4]
        if role == "moderators":
            if key not in GROUP_MODERATOR_PERMISSIONS:
                await callback.answer("دسترسی نامعتبر است.", show_alert=True)
                return
            permissions = await get_group_moderator_permissions(message.chat.id, user_id)
            await set_group_moderator_permission(message.chat.id, user_id, key, not permissions.get(key, False))
        else:
            permissions = await get_group_member_permissions(message.chat.id, user_id)
            await set_group_member_permission(message.chat.id, user_id, key, not permissions.get(key, False))
        await show_member_permissions(callback, role, user_id)
        await callback.answer("مجوز تغییر کرد.")
        return

    if action == "home":

        await message.edit_text(
            HOME_TEXT.strip(),
            reply_markup=home_keyboard()
        )

        await callback.answer()
        return

    # صفحه دسته‌بندی قفل‌ها
    if action == "locks":
        await show_category(callback, "page1")

        await callback.answer()
        return

    if action == "admins":
        await show_admins(callback)
        await callback.answer()
        return

    if action == "admin" and len(parts) == 3:
        try:
            user_id = int(parts[2])
        except ValueError:
            await callback.answer("شناسه نامعتبر است.", show_alert=True)
            return
        await show_admin_permissions(callback, user_id)
        await callback.answer()
        return

    if action == "adminperm" and len(parts) == 4:
        try:
            user_id = int(parts[2])
        except ValueError:
            await callback.answer("شناسه نامعتبر است.", show_alert=True)
            return
        key = parts[3]
        if key not in ADMIN_PERMISSION_LABELS or not await is_admin_user(user_id):
            await callback.answer("دسترسی نامعتبر است.", show_alert=True)
            return
        permissions = await get_admin_permissions(user_id)
        await set_admin_permission(user_id, key, key not in permissions)
        await show_admin_permissions(callback, user_id)
        await callback.answer("دسترسی تغییر کرد.")
        return

    if action == "adminremove" and len(parts) == 3:
        try:
            user_id = int(parts[2])
            await remove_admin_user(user_id)
        except ValueError:
            await callback.answer("شناسه نامعتبر است.", show_alert=True)
            return
        await show_admins(callback)
        await callback.answer("ادمین حذف شد.")
        return

    # ورود به دسته‌بندی
    if action == "category" and len(parts) == 3:

        category = parts[2]

        await show_category(
            callback,
            category
        )

        await callback.answer()
        return

    # تغییر وضعیت قفل
    if action == "toggle" and len(parts) == 3:

        key = parts[2]

        category = next(
            (
                name
                for name, data in LOCK_CATEGORIES.items()
                if key in data["locks"]
            ),
            None
        )

        if not category:
            await callback.answer(
                "قفل نامعتبر است.",
                show_alert=True
            )
            return

        locks = await get_group_locks(
            message.chat.id
        )

        enabled = not locks.get(key, False)

        try:
            await set_group_lock(
                message.chat.id,
                key,
                enabled
            )

            await show_category(
                callback,
                category
            )

            status = "فعال شد 🔒" if enabled else "غیرفعال شد 🔓"

            await callback.answer(
                f"{LOCK_CATEGORIES[category]['locks'][key]} {status}"
            )

        except Exception:
            await callback.answer(
                "خطا در تغییر وضعیت قفل.",
                show_alert=True
            )

        return

    if action == "security":
        settings = await get_group_moderation_settings(message.chat.id)
        await message.edit_text("🛡 مدیریت ضداسپم\n\nوضعیت قابلیت‌های ضداسپم را انتخاب کنید:", reply_markup=antispam_keyboard(settings))
        await callback.answer()
        return

    if action == "antispam" and len(parts) == 3:
        key = parts[2]
        settings = await get_group_moderation_settings(message.chat.id)
        if key not in {"flood_enabled", "spam_enabled", "link_enabled", "ads_enabled"}:
            await callback.answer("تنظیم نامعتبر است.", show_alert=True)
            return
        await update_group_moderation_setting(message.chat.id, key, not bool(settings.get(key, 0)))
        settings = await get_group_moderation_settings(message.chat.id)
        await message.edit_reply_markup(reply_markup=antispam_keyboard(settings))
        await callback.answer("وضعیت ضداسپم تغییر کرد.")
        return

    if action == "security_logs":
        logs = await get_security_logs(message.chat.id, limit=20)
        if not logs:
            text = "📋 گزارش امنیتی خالی است."
        else:
            text = "📋 آخرین تخلفات امنیتی:\n\n" + "\n".join(
                f"• {x['full_name'] or x['user_id']} — {x['violation_type']} — {x['punishment']}"
                for x in logs
            )
        await message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🗑 پاک‌سازی گزارش‌ها", callback_data="gpanel:security_logs_clear")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:security")],
        ]))
        await callback.answer()
        return

    if action == "security_logs_clear":
        await clear_security_logs(message.chat.id)
        await callback.answer("گزارش‌ها پاک شدند.")
        await message.edit_text("📋 گزارش امنیتی خالی است.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت", callback_data="gpanel:security")]]))
        return

    if action == "lists":
        await message.edit_text("📋 لیست‌ها\n\nبخش موردنظر را انتخاب کنید:", reply_markup=lists_keyboard())
        await callback.answer()
        return

    if action == "stats":
        await message.edit_text("📊 آمار فعالیت گروه\n\nبخش موردنظر را انتخاب کنید:", reply_markup=activity_stats_keyboard())
        await callback.answer()
        return

    stats_pages = {
        "stats_daily": "📈 آمار روزانه فعالیت‌ها",
        "stats_top_daily": "👥 ۳۰ نفر برتر فعالیت",
        "stats_roles": "⭐ فعالیت روزانه مقام‌داران",
        "stats_invites": "🪂 ۳۰ نفر برتر افزودن عضو",
        "stats_weekly": "📅 آمار هفتگی فعالیت کاربران",
        "stats_top_weekly": "🗓️ آمار برترین‌های هفتگی",
        "stats_total": "🌐 آمار کل فعالیت کاربران",
        "stats_auto": "📝 تنظیم ارسال آمار خودکار",
    }
    if action in stats_pages:
        await message.edit_text(f"{stats_pages[action]}\n\nاین بخش در مرحله بعد فعال می‌شود.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت به آمار فعالیت", callback_data="gpanel:stats")]]))
        await callback.answer()
        return

    # بروزرسانی صفحه
    if action == "refresh" and len(parts) == 3:

        category = parts[2]

        await show_category(
            callback,
            category
        )

        await callback.answer(
            "وضعیت قفل‌ها بروزرسانی شد."
        )

        return

    # بستن پنل
    if action == "close":

        try:
            await message.delete()

            await callback.answer(
                "پنل بسته شد."
            )

        except Exception:
            await callback.answer(
                "امکان بستن پنل وجود ندارد.",
                show_alert=True
            )

        return

    # بخش‌های در حال توسعه
    placeholders = {
        "admins": "👥 مدیریت ادمین‌ها\n\nاین بخش برای مدیریت دسترسی مدیران گروه آماده می‌شود.",
        "advanced": "⚙️ تنظیمات پیشرفته\n\nتنظیمات امنیتی گروه در این بخش قرار می‌گیرد.",
        "security": "🛡 بخش امنیت و ضداسپم هنوز پیاده‌سازی نشده است.",
        "members": "👥 بخش مدیریت اعضا هنوز پیاده‌سازی نشده است.",
        "ai": "🤖 بخش هوش مصنوعی هنوز به پنل گروه متصل نشده است.",
        "stats": "📊 بخش آمار گروه هنوز پیاده‌سازی نشده است.",
    }

    if action in placeholders:

        await callback.answer(
            placeholders[action],
            show_alert=True
        )

        return

    await callback.answer(
        "دستور پنل شناخته نشد.",
        show_alert=True
    )
