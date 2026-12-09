
from aiogram import Router, F
from datetime import datetime, timezone
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State

from config.settings import ADMIN_IDS, BOT_VERSION, OWNER_ID
from database.db import (
    get_setting,
    set_setting,
    is_bot_enabled,
    set_bot_enabled
)
from database.db import get_open_support_tickets
from database.db import (
    add_product, get_products, set_product_active,
    get_group_subscription, get_group_subscriptions,
    create_group_subscription, renew_group_subscription,
    deactivate_group_subscription,
    is_group_bot_enabled, set_group_bot_enabled,
    add_admin_user, remove_admin_user, get_admin_users, is_admin_user,
    get_admin_permissions, set_admin_permission,
    get_vip_count,
    init_ai_keys_db, save_group_ai_key, get_group_ai_config,
    delete_group_ai_key, set_group_ai_status, get_all_group_ai_keys,
)

router = Router()


# =====================================
# STATES
# =====================================

class TextSettingsStates(StatesGroup):
    waiting_for_welcome_text = State()
    waiting_for_start_text = State()
    waiting_for_join_success_text = State()


class ChannelSettingsStates(StatesGroup):
    waiting_for_channel_url = State()


class ProductStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_price = State()
    waiting_for_duration = State()
    choosing_features = State()


class GroupSubscriptionStates(StatesGroup):
    waiting_for_chat_id = State()
    waiting_for_owner_id = State()
    choosing_product = State()
    waiting_for_owner_message = State()
    waiting_for_new_admin_id = State()


class GroupAIStates(StatesGroup):
    waiting_for_chat_id = State()
    waiting_for_api_key = State()


# =====================================
# KEYBOARD HELPERS
# =====================================

def button(text, callback):
    return InlineKeyboardButton(
        text=text,
        callback_data=callback
    )


def back_button(callback):
    return [button("🔙 بازگشت", callback)]


# =====================================
# MAIN MENU
# =====================================

def admin_main_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button("⚙️ تنظیمات ربات", "bot_settings"),
                button("🎧 پشتیبانی", "support_menu")
            ],
            [
                button("💰 مالی", "finance_menu"),
                button("🤖 هوش مصنوعی", "ai_menu")
            ],
            [
                button("👮 ادمین", "admins_menu"),
                button("🔐 دسترسی دادن", "access_menu")
            ],
            [
                button("📦 محصولات", "products_menu"),
                button("👥 کاربران", "users_menu")
            ],
        ]
    )


# =====================================
# BOT SETTINGS MENU
# =====================================

def bot_settings_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "🔐 عضویت اجباری کانال و گروه",
                    "settings_force_join"
                )
            ],
            [
                button("📢 تنظیم کانال ربات", "edit_bot_channel")
            ],
            [
                button("📝 تنظیمات متن‌ها", "text_settings")
            ],
            [
                button(
                    "🔌 روشن / خاموش کردن ربات",
                    "bot_status_menu"
                )
            ],
            back_button("admin_home")
        ]
    )


# =====================================
# TEXT SETTINGS MENU
# =====================================

def text_settings_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button("👋 پیام خوشامدگویی", "edit_welcome_text")
            ],
            [
                button("🚀 پیام شروع ربات", "edit_start_text")
            ],
            [
                button("🔐 پیام عضویت اجباری", "fj_text")
            ],
            [
                button("✅ پیام تأیید عضویت", "edit_join_success_text")
            ],
            back_button("bot_settings")
        ]
    )


# =====================================
# OTHER SECTION MENUS
# =====================================

SECTION_MENUS = {

    "support_menu": {
        "text": (
            "🎧 مدیریت پشتیبانی\n\n"
            "از این قسمت می‌توانی بخش پشتیبانی ربات را مدیریت کنی."
        ),
        "buttons": [
            [button("📨 تیکت‌های پشتیبانی", "support_tickets")],
            [button("📝 تنظیم متن پشتیبانی", "demo_support_text")]
        ]
    },

    "finance_menu": {
        "text": (
            "💰 مدیریت مالی\n\n"
            "در این قسمت تنظیمات مالی و تراکنش‌ها قرار می‌گیرند."
        ),
        "buttons": [
            [button("💳 تراکنش‌ها", "demo_transactions")],
            [button("⚙️ تنظیمات پرداخت", "demo_payment")]
        ]
    },

    "ai_menu": {
        "text": (
            "🤖 مدیریت هوش مصنوعی\n\n"
            "کلید اختصاصی هر گروه را مدیریت کن."
        ),
        "buttons": [
            [button("➕ ثبت کلید برای گروه", "ai_key_add")],
            [button("📋 فهرست کلیدها", "ai_key_list")]
        ]
    },

    "admins_menu": {
        "text": (
            "👮 مدیریت ادمین‌ها\n\n"
            "مدیریت افرادی که به پنل ادمین دسترسی دارند."
        ),
        "buttons": [
            [button("➕ افزودن ادمین", "admin_add_start")],
            [button("➖ حذف ادمین", "admin_remove_list")],
            [button("📋 فهرست ادمین‌ها و تنظیم دسترسی", "admin_manage_list")]
        ]
    },

    "access_menu": {
        "text": (
            "🔐 مدیریت دسترسی‌ها\n\n"
            "از این قسمت می‌توانی دسترسی کاربران را مدیریت کنی."
        ),
        "buttons": [
            [button("👥 مدیریت گروه‌ها", "group_access_menu")]
        ]
    },

    "products_menu": {
        "text": (
            "📦 مدیریت محصولات\n\n"
            "از این بخش می‌توانی محصولات اشتراک را مدیریت کنی.\n"
            "نام، مبلغ، مدت و امکانات هر محصول را خودت تعیین می‌کنی."
        ),
        "buttons": [
            [button("➕ افزودن محصول", "product_add")],
            [button("📋 فهرست محصولات", "product_list")]
        ]
    },

    "group_access_menu": {
        "text": (
            "👥 مدیریت گروه‌ها و اشتراک‌ها\n\n"
            "ثبت گروه، مشاهده وضعیت، تمدید و لغو اشتراک."
        ),
        "buttons": [
            [button("➕ ثبت گروه و فعال‌سازی اشتراک", "group_subscription_add")],
            [button("📋 فهرست گروه‌ها", "group_subscription_list")],
        ]
    },

    "users_menu": {
        "text": (
            "👥 مدیریت کاربران\n\n"
            "اطلاعات و وضعیت کاربران ربات."
        ),
        "buttons": [
            [button("🔎 جستجوی کاربر", "demo_search_user")],
            [button("📋 فهرست کاربران", "demo_users_list")]
        ]
    }
}


# =====================================
# DEMO PAGES AND THEIR PARENT MENUS
# =====================================

DEMO_PAGES = {

    "demo_support_messages": {
        "title": "📨 مدیریت پیام‌های پشتیبانی",
        "back": "support_menu"
    },

    "demo_support_text": {
        "title": "📝 تنظیم متن پشتیبانی",
        "back": "support_menu"
    },

    "demo_transactions": {
        "title": "💳 فهرست تراکنش‌ها",
        "back": "finance_menu"
    },

    "demo_payment": {
        "title": "⚙️ تنظیمات پرداخت",
        "back": "finance_menu"
    },

    "demo_ai_settings": {
        "title": "🤖 تنظیمات هوش مصنوعی",
        "back": "ai_menu"
    },

    "demo_ai_stats": {
        "title": "📊 آمار استفاده از هوش مصنوعی",
        "back": "ai_menu"
    },

    "demo_add_admin": {
        "title": "➕ افزودن ادمین",
        "back": "admins_menu"
    },

    "demo_remove_admin": {
        "title": "➖ حذف ادمین",
        "back": "admins_menu"
    },

    "demo_admin_list": {
        "title": "📋 فهرست ادمین‌ها",
        "back": "admins_menu"
    },

    "demo_grant_access": {
        "title": "➕ اعطای دسترسی",
        "back": "access_menu"
    },

    "demo_remove_access": {
        "title": "➖ لغو دسترسی",
        "back": "access_menu"
    },

    "demo_add_product": {
        "title": "➕ افزودن محصول",
        "back": "products_menu"
    },

    "demo_products_list": {
        "title": "📋 فهرست محصولات",
        "back": "products_menu"
    },

    "demo_search_user": {
        "title": "🔎 جستجوی کاربر",
        "back": "users_menu"
    },

    "demo_users_list": {
        "title": "📋 فهرست کاربران",
        "back": "users_menu"
    }
}


# =====================================
# ADMIN ACCESS CONTROL
# =====================================

PERMISSION_LABELS = {
    "bot_settings": "⚙️ تنظیمات ربات",
    "support_menu": "🎧 پشتیبانی",
    "finance_menu": "💰 مالی",
    "ai_menu": "🤖 هوش مصنوعی",
    "products_menu": "📦 محصولات",
    "users_menu": "👥 کاربران",
    "group_access_menu": "👥 مدیریت گروه‌ها",
}

async def is_authorized_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS or await is_admin_user(user_id)

async def required_permission(event, data):
    if isinstance(event, CallbackQuery):
        key = event.data or ""
        if key in {"admin_home", "admins_menu", "access_menu", "admin_add_start", "admin_manage_list"} or key.startswith("admin_"):
            return "__owner__"
        if key in SECTION_MENUS:
            return key
        if key == "bot_settings" or key.startswith(("text_", "edit_", "bot_", "settings_", "fj_")):
            return "bot_settings"
        if key.startswith("support_"):
            return "support_menu"
        if key.startswith("product_"):
            return "products_menu"
        if key.startswith("group_") or key.startswith("group_sub_"):
            return "group_access_menu"
        if key.startswith("demo_"):
            page = DEMO_PAGES.get(key, {})
            return page.get("back", "__owner__")
    if isinstance(event, Message):
        state = data.get("state")
        current = await state.get_state() if state else None
        if current:
            if current.startswith("ProductStates"):
                return "products_menu"
            if current.startswith("GroupSubscriptionStates"):
                return "group_access_menu"
            if current.startswith("TextSettingsStates") or current.startswith("ChannelSettingsStates"):
                return "bot_settings"
    return None

class AdminPermissionMiddleware:
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if not user:
            return await handler(event, data)
        if user.id in ADMIN_IDS:
            return await handler(event, data)
        if not await is_admin_user(user.id):
            if isinstance(event, Message):
                await event.answer("⛔ شما دسترسی به پنل مدیریت ندارید.")
            else:
                await event.answer("⛔ دسترسی ندارید.", show_alert=True)
            return None
        required = await required_permission(event, data)
        if required == "__owner__":
            await event.answer("⛔ این بخش فقط برای مالک اصلی ربات است.", show_alert=True) if isinstance(event, CallbackQuery) else event.answer("⛔ این بخش فقط برای مالک اصلی ربات است.")
            return None
        if required and required not in await get_admin_permissions(user.id):
            if isinstance(event, Message):
                await event.answer("⛔ دسترسی شما به این بخش فعال نشده است.")
            else:
                await event.answer("⛔ دسترسی شما به این بخش فعال نشده است.", show_alert=True)
            return None
        return await handler(event, data)

router.message.middleware(AdminPermissionMiddleware())
router.callback_query.middleware(AdminPermissionMiddleware())

# =====================================
# ADMIN PANEL
# =====================================

@router.message(Command("admin"))
async def admin_panel(message: Message):

    if not await is_authorized_admin(message.from_user.id):
        await message.answer(
            "⛔ شما دسترسی به پنل مدیریت ندارید."
        )
        return

    vip_count = await get_vip_count()
    await message.answer(
        f"🛡 پنل مدیریت NR SEC BOT | نسخه {BOT_VERSION}\n\n"
        f"⭐ اعضای ویژه: {vip_count}\n\n"
        "به پنل مدیریت خوش آمدید.\n"
        "بخش موردنظر را انتخاب کن:",
        reply_markup=admin_main_menu()
    )


# =====================================
# BACK TO MAIN MENU
# =====================================

@router.callback_query(F.data == "admin_home")
async def back_to_admin(callback: CallbackQuery):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    vip_count = await get_vip_count()
    await callback.message.edit_text(
        f"🛡 پنل مدیریت NR SEC BOT | نسخه {BOT_VERSION}\n\n"
        f"⭐ اعضای ویژه: {vip_count}\n\n"
        "به پنل مدیریت خوش آمدید.\n"
        "بخش موردنظر را انتخاب کن:",
        reply_markup=admin_main_menu()
    )

    await callback.answer()


# =====================================
# BOT SETTINGS
# =====================================

@router.callback_query(F.data == "bot_settings")
async def show_bot_settings(callback: CallbackQuery):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    await callback.message.edit_text(
        "⚙️ تنظیمات ربات\n\n"
        "در این بخش می‌توانی تنظیمات اصلی ربات را مدیریت کنی.",
        reply_markup=bot_settings_menu()
    )

    await callback.answer()


# =====================================
# OTHER SECTION NAVIGATION
# =====================================

@router.callback_query(F.data.in_(set(SECTION_MENUS.keys())))
async def show_other_sections(callback: CallbackQuery):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    page = SECTION_MENUS[callback.data]

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=page["buttons"] + [
            back_button("admin_home")
        ]
    )

    await callback.message.edit_text(
        page["text"],
        reply_markup=keyboard
    )

    await callback.answer()


# =====================================
# DEMO PAGE NAVIGATION
# =====================================

@router.callback_query(F.data.in_(set(DEMO_PAGES.keys())))
async def show_demo_page(callback: CallbackQuery):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    page = DEMO_PAGES[callback.data]

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            back_button(page["back"])
        ]
    )

    await callback.message.edit_text(
        f"{page['title']}\n\n"
        "ℹ️ این بخش در حال حاضر فقط منوی نمایشی دارد.\n"
        "عملیات این قسمت در مرحله بعد پیاده‌سازی می‌شود.",
        reply_markup=keyboard
    )

    await callback.answer()


# =====================================
# TEXT SETTINGS
# =====================================

@router.callback_query(F.data == "text_settings")
async def show_text_settings(callback: CallbackQuery):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    await callback.message.edit_text(
        "📝 تنظیمات متن‌ها\n\n"
        "متنی را که می‌خواهی تغییر بدهی انتخاب کن:",
        reply_markup=text_settings_menu()
    )

    await callback.answer()


# =====================================
# BEGIN TEXT EDIT
# =====================================

async def begin_text_edit(
    callback,
    state,
    setting_key,
    state_value,
    title
):

    current_text = await get_setting(setting_key)

    await state.set_state(state_value)

    await state.update_data(
        panel_chat_id=callback.message.chat.id,
        panel_message_id=callback.message.message_id
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            back_button("cancel_text_edit")
        ]
    )

    await callback.message.edit_text(
        f"{title}\n\n"
        f"متن فعلی:\n{current_text or 'متن پیش‌فرض'}\n\n"
        "✏️ متن جدید را در یک پیام ارسال کن:",
        reply_markup=keyboard
    )

    await callback.answer()


# =====================================
# EDIT WELCOME TEXT
# =====================================

@router.callback_query(F.data == "edit_welcome_text")
async def start_edit_welcome_text(
    callback: CallbackQuery,
    state: FSMContext
):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    await begin_text_edit(
        callback,
        state,
        "welcome_text",
        TextSettingsStates.waiting_for_welcome_text,
        "👋 تنظیم پیام خوشامدگویی"
    )


# =====================================
# EDIT START TEXT
# =====================================

@router.callback_query(F.data == "edit_start_text")
async def start_edit_start_text(
    callback: CallbackQuery,
    state: FSMContext
):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    await begin_text_edit(
        callback,
        state,
        "start_text",
        TextSettingsStates.waiting_for_start_text,
        "🚀 تنظیم پیام شروع ربات"
    )


# =====================================
# EDIT JOIN SUCCESS TEXT
# =====================================

@router.callback_query(F.data == "edit_join_success_text")
async def start_edit_join_success_text(
    callback: CallbackQuery,
    state: FSMContext
):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    await begin_text_edit(
        callback,
        state,
        "join_success_text",
        TextSettingsStates.waiting_for_join_success_text,
        "✅ تنظیم پیام تأیید عضویت"
    )


# =====================================
# CANCEL TEXT EDIT
# =====================================

@router.callback_query(F.data == "cancel_text_edit")
async def cancel_text_edit(
    callback: CallbackQuery,
    state: FSMContext
):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    await state.clear()

    await callback.message.edit_text(
        "📝 تنظیمات متن‌ها\n\n"
        "عملیات ویرایش لغو شد.\n"
        "متنی را انتخاب کن:",
        reply_markup=text_settings_menu()
    )

    await callback.answer("ویرایش لغو شد.")


# =====================================
# SAVE TEXT AND UPDATE PANEL
# =====================================

async def save_text_and_update_panel(
    message: Message,
    state: FSMContext,
    setting_key,
    success_text
):

    if not await is_authorized_admin(message.from_user.id):
        return

    data = await state.get_data()

    if not message.text or not message.text.strip():

        if (
            data.get("panel_chat_id") is not None
            and data.get("panel_message_id") is not None
        ):

            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    back_button("cancel_text_edit")
                ]
            )

            await message.bot.edit_message_text(
                chat_id=data["panel_chat_id"],
                message_id=data["panel_message_id"],
                text=(
                    "❌ متن معتبر نیست.\n\n"
                    "لطفاً یک متن جدید ارسال کن."
                ),
                reply_markup=keyboard
            )

        return

    await set_setting(
        setting_key,
        message.text.strip()
    )

    await state.clear()

    if (
        data.get("panel_chat_id") is not None
        and data.get("panel_message_id") is not None
    ):

        await message.bot.edit_message_text(
            chat_id=data["panel_chat_id"],
            message_id=data["panel_message_id"],
            text=(
                f"✅ {success_text}\n\n"
                "📝 تنظیمات متن‌ها\n"
                "برای تغییر متن دیگری انتخاب کن:"
            ),
            reply_markup=text_settings_menu()
        )


# =====================================
# SAVE WELCOME TEXT
# =====================================

@router.message(TextSettingsStates.waiting_for_welcome_text)
async def save_welcome_text(
    message: Message,
    state: FSMContext
):

    await save_text_and_update_panel(
        message,
        state,
        "welcome_text",
        "متن خوشامدگویی با موفقیت ذخیره شد."
    )


# =====================================
# SAVE START TEXT
# =====================================

@router.message(TextSettingsStates.waiting_for_start_text)
async def save_start_text(
    message: Message,
    state: FSMContext
):

    await save_text_and_update_panel(
        message,
        state,
        "start_text",
        "متن شروع ربات با موفقیت ذخیره شد."
    )


# =====================================
# SAVE JOIN SUCCESS TEXT
# =====================================

@router.message(TextSettingsStates.waiting_for_join_success_text)
async def save_join_success_text(
    message: Message,
    state: FSMContext
):

    await save_text_and_update_panel(
        message,
        state,
        "join_success_text",
        "متن تأیید عضویت با موفقیت ذخیره شد."
    )


# =====================================
# BOT ON / OFF KEYBOARD
# =====================================

def bot_status_keyboard(enabled):

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                button(
                    "🔴 خاموش کردن ربات" if enabled
                    else "🟢 روشن کردن ربات",
                    "bot_off" if enabled
                    else "bot_on"
                )
            ],
            back_button("bot_settings")
        ]
    )


# =====================================
# BOT STATUS MENU
# =====================================

@router.callback_query(F.data == "bot_status_menu")
async def show_bot_status(callback: CallbackQuery):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    enabled = await is_bot_enabled()

    await callback.message.edit_text(
        "🔌 مدیریت وضعیت ربات\n\n"
        f"وضعیت فعلی: "
        f"{'🟢 ربات روشن است' if enabled else '🔴 ربات خاموش است'}\n\n"
        "برای تغییر وضعیت، دکمه زیر را انتخاب کن:",
        reply_markup=bot_status_keyboard(enabled)
    )

    await callback.answer()


# =====================================
# CHANGE BOT STATUS
# =====================================

@router.callback_query(F.data.in_({"bot_on", "bot_off"}))
async def change_bot_status(callback: CallbackQuery):

    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer(
            "⛔ دسترسی ندارید.",
            show_alert=True
        )
        return

    enabled = callback.data == "bot_on"

    await set_bot_enabled(enabled)

    await callback.message.edit_text(
        f"{'🟢 ربات روشن شد.' if enabled else '🔴 ربات خاموش شد.'}\n\n"
        f"وضعیت فعلی: {'روشن' if enabled else 'خاموش'}",
        reply_markup=bot_status_keyboard(enabled)
    )

    await callback.answer("وضعیت تغییر کرد.")


@router.callback_query(F.data == "edit_bot_channel")
async def edit_bot_channel(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return

    current_url = await get_setting("bot_channel_url")
    await state.set_state(ChannelSettingsStates.waiting_for_channel_url)
    await state.update_data(
        panel_chat_id=callback.message.chat.id,
        panel_message_id=callback.message.message_id
    )
    await callback.message.edit_text(
        "📢 تنظیم کانال ربات\n\n"
        f"لینک فعلی: {current_url or 'تنظیم نشده'}\n\n"
        "لینک کانال را ارسال کن، مانند:\nhttps://t.me/MyChannel\n\n"
        "یا آیدی کانال را با @ ارسال کن.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[back_button("cancel_channel_edit")]
        )
    )
    await callback.answer()


@router.message(ChannelSettingsStates.waiting_for_channel_url)
async def save_bot_channel(message: Message, state: FSMContext):
    if not await is_authorized_admin(message.from_user.id):
        return
    if not message.text:
        await message.answer("❌ لطفاً لینک یا آیدی کانال را به‌صورت متن ارسال کن.")
        return

    channel_url = message.text.strip()
    if channel_url.startswith("@"):
        channel_url = "https://t.me/" + channel_url[1:]
    if not channel_url.startswith("https://t.me/"):
        await message.answer("❌ لینک معتبر نیست.\nمثال: https://t.me/MyChannel")
        return

    await set_setting("bot_channel_url", channel_url)
    data = await state.get_data()
    await state.clear()
    if data.get("panel_chat_id") and data.get("panel_message_id"):
        await message.bot.edit_message_text(
            chat_id=data["panel_chat_id"],
            message_id=data["panel_message_id"],
            text="✅ لینک کانال ربات ذخیره شد.\n\n⚙️ تنظیمات ربات",
            reply_markup=bot_settings_menu()
        )
    await message.answer("✅ لینک کانال با موفقیت ذخیره شد.")


@router.callback_query(F.data == "cancel_channel_edit")
async def cancel_channel_edit(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    await state.clear()
    await callback.message.edit_text("⚙️ تنظیمات ربات", reply_markup=bot_settings_menu())
    await callback.answer("عملیات لغو شد.")


@router.callback_query(F.data == "support_tickets")
async def show_support_tickets(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return

    tickets = await get_open_support_tickets()
    if not tickets:
        text = "📨 تیکت‌های پشتیبانی\n\nتیکت بازی وجود ندارد."
    else:
        text = "📨 تیکت‌های باز:\n\n" + "\n\n".join(
            f"🎫 #{item[0]} | کاربر: {item[1]}\n{item[2]}"
            for item in tickets[:20]
        )

    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔙 بازگشت", callback_data="support_menu")
        ]])
    )
    await callback.answer()


def product_features_keyboard(features):
    return InlineKeyboardMarkup(inline_keyboard=[
        [button(("✅ " if "main_bot" in features else "⬜ ") + "ربات اصلی", "product_feature_main")],
        [button(("✅ " if "music_bot" in features else "⬜ ") + "ربات موزیک پلیر", "product_feature_music")],
        [button(("✅ " if "ai" in features else "⬜ ") + "هوش مصنوعی", "product_feature_ai")],
        [button("💾 ذخیره محصول", "product_save")],
        [button("❌ لغو", "product_cancel")]
    ])


@router.callback_query(F.data == "product_add")
async def product_add_start(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    await state.clear()
    await state.set_state(ProductStates.waiting_for_name)
    await callback.message.edit_text("➕ افزودن محصول جدید\n\nنام محصول را ارسال کن:")
    await callback.answer()


@router.message(ProductStates.waiting_for_name)
async def product_receive_name(message: Message, state: FSMContext):
    if not await is_authorized_admin(message.from_user.id):
        return
    if not message.text or not message.text.strip():
        await message.answer("❌ نام محصول معتبر نیست.")
        return
    await state.update_data(product_name=message.text.strip())
    await state.set_state(ProductStates.waiting_for_price)
    await message.answer("💰 مبلغ محصول را به تومان و فقط به‌صورت عدد ارسال کن:")


@router.message(ProductStates.waiting_for_price)
async def product_receive_price(message: Message, state: FSMContext):
    if not await is_authorized_admin(message.from_user.id):
        return
    try:
        price = int(message.text.strip())
        if price < 0:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("❌ مبلغ باید عدد صحیح و غیرمنفی باشد.")
        return
    await state.update_data(product_price=price)
    await state.set_state(ProductStates.waiting_for_duration)
    await message.answer("📅 مدت اشتراک را به روز وارد کن:")


@router.message(ProductStates.waiting_for_duration)
async def product_receive_duration(message: Message, state: FSMContext):
    if not await is_authorized_admin(message.from_user.id):
        return
    try:
        days = int(message.text.strip())
        if days < 1:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("❌ مدت اشتراک باید بزرگ‌تر از صفر باشد.")
        return
    await state.update_data(product_duration=days, product_features=[])
    await state.set_state(ProductStates.choosing_features)
    await message.answer("⚙️ امکانات محصول را انتخاب کن:", reply_markup=product_features_keyboard([]))


@router.callback_query(ProductStates.choosing_features, F.data.in_({"product_feature_main", "product_feature_music", "product_feature_ai"}))
async def product_toggle_feature(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    data = await state.get_data()
    features = data.get("product_features", [])
    feature = {"product_feature_main": "main_bot", "product_feature_music": "music_bot", "product_feature_ai": "ai"}[callback.data]
    if feature in features:
        features.remove(feature)
    else:
        features.append(feature)
    await state.update_data(product_features=features)
    await callback.message.edit_reply_markup(reply_markup=product_features_keyboard(features))
    await callback.answer("امکانات به‌روزرسانی شد.")


@router.callback_query(ProductStates.choosing_features, F.data == "product_save")
async def product_save(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    data = await state.get_data()
    features = data.get("product_features", [])
    if not features:
        await callback.answer("حداقل یک امکان را انتخاب کن.", show_alert=True)
        return
    product_id = await add_product(data["product_name"], data["product_price"], data["product_duration"], features)
    await state.clear()
    selected = "، ".join({"main_bot": "ربات اصلی", "music_bot": "موزیک پلیر", "ai": "هوش مصنوعی"}[item] for item in features)
    await callback.message.edit_text(
        "✅ محصول با موفقیت ثبت شد.\n\n"
        f" {product_id}\n📦 {data['product_name']}\n"
        f"💰 {data['product_price']:,} تومان\n📅 {data['product_duration']} روز\n"
        f"⚙️ {selected}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button("🔙 بازگشت به محصولات", "products_menu")]])
    )
    await callback.answer("محصول ذخیره شد.")


@router.callback_query(F.data == "product_cancel")
async def product_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(SECTION_MENUS["products_menu"]["text"], reply_markup=InlineKeyboardMarkup(inline_keyboard=SECTION_MENUS["products_menu"]["buttons"] + [back_button("admin_home")]))
    await callback.answer("عملیات لغو شد.")


@router.callback_query(F.data == "product_list")
async def product_list(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    products = await get_products()
    if not products:
        await callback.message.edit_text("📋 هنوز محصولی ثبت نشده است.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button("➕ افزودن محصول", "product_add")], [button("🔙 بازگشت", "products_menu")]]))
        await callback.answer()
        return
    names = {"main_bot": "ربات اصلی", "music_bot": "موزیک پلیر", "ai": "هوش مصنوعی"}
    lines, buttons = ["📋 فهرست محصولات:\n"], []
    for product in products:
        features = "، ".join(names.get(item, item) for item in product["features"])
        lines.append(f"🆔 {product['id']} | {product['name']}\n💰 {product['price']:,} تومان\n📅 {product['duration_days']} روز\n⚙️ {features}\nوضعیت: {'🟢 فعال' if product['is_active'] else '🔴 غیرفعال'}\n")
        buttons.append([button(("🔴 غیرفعال کردن" if product["is_active"] else "🟢 فعال کردن") + f" | {product['name'][:20]}", f"product_toggle_{product['id']}")])
    buttons += [[button("➕ افزودن محصول", "product_add")], [button("🔙 بازگشت", "products_menu")]]
    await callback.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await callback.answer()


@router.callback_query(F.data.startswith("product_toggle_"))
async def product_toggle_status(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    product_id = int(callback.data.rsplit("_", 1)[1])
    products = await get_products()
    product = next((item for item in products if item["id"] == product_id), None)
    if not product:
        await callback.answer("محصول پیدا نشد.", show_alert=True)
        return
    await set_product_active(product_id, not product["is_active"])
    await callback.answer("وضعیت محصول تغییر کرد.")
    await product_list(callback)

# =====================================
# GROUP SUBSCRIPTION MANAGEMENT
# =====================================

def group_subscription_list_keyboard(subscriptions):
    rows = []
    for item in subscriptions:
        status = "🟢 اشتراک" if item["is_active"] else "🔴 اشتراک"
        bot_status = "روشن" if item.get("bot_enabled", True) else "خاموش"
        title = item.get("group_title") or str(item["chat_id"])[-12:]
        rows.append([button(
            f"{status} | {bot_status} | {title[:28]}",
            f"group_sub_view_{item['chat_id']}"
        )])
    rows.extend([
        [button("➕ ثبت گروه و اشتراک", "group_subscription_add")],
        [button("🔙 بازگشت", "group_access_menu")]
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data == "group_subscription_add")
async def group_subscription_add_start(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    await state.clear()
    await state.set_state(GroupSubscriptionStates.waiting_for_chat_id)
    await callback.message.edit_text(
        "➕ ثبت گروه و فعال‌سازی اشتراک\n\n"
        "شناسه عددی گروه (chat_id) را ارسال کن؛ معمولاً با ‎-100 شروع می‌شود."
    )
    await callback.answer()


@router.message(GroupSubscriptionStates.waiting_for_chat_id)
async def group_subscription_receive_chat_id(message: Message, state: FSMContext):
    if not await is_authorized_admin(message.from_user.id):
        return
    try:
        chat_id = int(message.text.strip())
        if chat_id >= 0:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("❌ شناسه گروه باید یک عدد منفی معتبر باشد.")
        return
    await state.update_data(group_chat_id=chat_id)
    await state.set_state(GroupSubscriptionStates.waiting_for_owner_id)
    await message.answer("شناسه عددی مالک گروه (owner_id) را ارسال کن:")


@router.message(GroupSubscriptionStates.waiting_for_owner_id)
async def group_subscription_receive_owner_id(message: Message, state: FSMContext):
    if not await is_authorized_admin(message.from_user.id):
        return
    try:
        owner_id = int(message.text.strip())
        if owner_id <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("❌ شناسه مالک باید یک عدد صحیح مثبت باشد.")
        return

    await state.update_data(group_owner_id=owner_id)
    products = await get_products(active_only=True)
    if not products:
        await state.clear()
        await message.answer("❌ محصول فعالی وجود ندارد؛ ابتدا یک محصول فعال بساز.")
        return

    rows = [[button(
        f"{p['name']} | {p['price']:,} تومان | {p['duration_days']} روز",
        f"group_sub_activate_{p['id']}"
    )] for p in products]
    rows.append([button("❌ لغو", "group_sub_cancel")])
    await state.set_state(GroupSubscriptionStates.choosing_product)
    await message.answer("📦 محصول موردنظر را انتخاب کن:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(GroupSubscriptionStates.choosing_product, F.data.startswith("group_sub_activate_"))
async def group_subscription_activate(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    try:
        product_id = int(callback.data.rsplit("_", 1)[1])
        data = await state.get_data()
        chat_id = int(data["group_chat_id"])
        owner_id = int(data["group_owner_id"])
        existing = await get_group_subscription(chat_id)
        if existing:
            await renew_group_subscription(chat_id, product_id)
            operation = "اشتراک قبلی تمدید و فعال شد"
        else:
            await create_group_subscription(chat_id, owner_id, product_id)
            operation = "گروه و اشتراک ثبت شد"

        item = await get_group_subscription(chat_id)
        await state.clear()
        await callback.message.edit_text(
            f"✅ {operation}\n\n"
            f"🆔 گروه: {item['chat_id']}\n"
            f"👤 مالک: {item['owner_id']}\n"
            f"📦 محصول: {item['product_name']}\n"
            f"💰 مبلغ: {item['price']:,} تومان\n"
            f"📅 مدت: {item['duration_days']} روز\n"
            f"⏳ انقضا: {item['expires_at']}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [button("📋 فهرست گروه‌ها", "group_subscription_list")],
                [button("🔙 مدیریت گروه‌ها", "group_access_menu")]
            ])
        )
        await callback.answer("اشتراک ثبت شد.")
    except (ValueError, KeyError):
        await callback.answer("اطلاعات ثبت اشتراک نامعتبر است.", show_alert=True)
    except Exception:
        await callback.answer("خطا در ثبت اشتراک؛ لاگ برنامه را بررسی کن.", show_alert=True)
        raise


@router.callback_query(F.data == "group_sub_cancel")
async def group_subscription_cancel(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    await state.clear()
    await callback.message.edit_text(
        SECTION_MENUS["group_access_menu"]["text"],
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=SECTION_MENUS["group_access_menu"]["buttons"] + [back_button("admin_home")]
        )
    )
    await callback.answer("عملیات لغو شد.")


@router.callback_query(F.data == "group_subscription_list")
async def group_subscription_list(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    items = await get_group_subscriptions()
    if not items:
        await callback.message.edit_text(
            "📋 هنوز اشتراکی برای گروهی ثبت نشده است.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [button("➕ ثبت گروه", "group_subscription_add")],
                [button("🔙 بازگشت", "group_access_menu")]
            ])
        )
    else:
        active = sum(bool(x["is_active"]) for x in items)
        enriched = []
        for item in items[:40]:
            item = dict(item)
            try:
                chat_info = await callback.bot.get_chat(item["chat_id"])
                item["group_title"] = chat_info.title or str(item["chat_id"])
            except Exception:
                item["group_title"] = str(item["chat_id"])
            item["bot_enabled"] = await is_group_bot_enabled(item["chat_id"])
            enriched.append(item)
        await callback.message.edit_text(
            f"📋 گروه‌ها و اشتراک‌ها\n\nکل: {len(items)} | فعال: {active} | غیرفعال: {len(items)-active}\n"
            "برای مشاهده جزئیات انتخاب کن:",
            reply_markup=group_subscription_list_keyboard(enriched)
        )
    await callback.answer()


@router.callback_query(F.data.startswith("group_sub_view_"))
async def group_subscription_view(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    try:
        chat_id = int(callback.data.rsplit("_", 1)[1])
    except ValueError:
        await callback.answer("شناسه گروه نامعتبر است.", show_alert=True)
        return
    item = await get_group_subscription(chat_id)
    if not item:
        await callback.answer("گروه پیدا نشد.", show_alert=True)
        return

    try:
        expired = datetime.fromisoformat(item["expires_at"]) <= datetime.now(timezone.utc)
    except (ValueError, TypeError):
        expired = False
    active = item["is_active"] and not expired
    feature_names = {"main_bot": "ربات اصلی", "music_bot": "موزیک پلیر"}
    features = "، ".join(feature_names.get(x, x) for x in item["features"]) or "ندارد"
    try:
        group_info = await callback.bot.get_chat(chat_id)
        group_title = group_info.title or str(chat_id)
    except Exception:
        group_title = str(chat_id)
    try:
        owner_info = await callback.bot.get_chat(item["owner_id"])
        owner_title = owner_info.full_name
    except Exception:
        owner_title = str(item["owner_id"])
    bot_enabled = await is_group_bot_enabled(chat_id)
    rows = [[button("🔄 تمدید / تغییر محصول", f"group_sub_renew_{chat_id}")]]
    rows.append([button("🔴 خاموش‌کردن ربات در گروه" if bot_enabled else "🟢 روشن‌کردن ربات در گروه", f"group_bot_toggle_{chat_id}")])
    rows.append([button("✉️ پیام به مالک گروه", f"group_owner_message_{chat_id}")])
    if item["is_active"]:
        rows.append([button("⛔ لغو اشتراک", f"group_sub_deactivate_{chat_id}")])
    rows.append([button("🔙 فهرست گروه‌ها", "group_subscription_list")])

    await callback.message.edit_text(
        "👥 جزئیات گروه\n\n"
        f"🏷 نام گروه: {group_title}\n🆔 شناسه گروه: {item['chat_id']}\n👤 مالک: {owner_title} ({item['owner_id']})\n"
        f"📦 محصول: {item['product_name']}\n💰 مبلغ: {item['price']:,} تومان\n"
        f"📅 مدت: {item['duration_days']} روز\n⚙️ امکانات: {features}\n"
        f"🗓 شروع: {item['started_at']}\n⏳ انقضا: {item['expires_at']}\n"
        f"وضعیت: {'🟢 فعال' if active else '🔴 منقضی یا غیرفعال'}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("group_sub_renew_"))
async def group_subscription_renew_menu(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    try:
        chat_id = int(callback.data.rsplit("_", 1)[1])
    except ValueError:
        await callback.answer("شناسه گروه نامعتبر است.", show_alert=True)
        return
    if not await get_group_subscription(chat_id):
        await callback.answer("گروه پیدا نشد.", show_alert=True)
        return
    products = await get_products(active_only=True)
    if not products:
        await callback.answer("محصول فعالی وجود ندارد.", show_alert=True)
        return
    rows = [[button(
        f"{p['name']} | {p['price']:,} تومان | {p['duration_days']} روز",
        f"group_sub_applyrenew_{chat_id}_{p['id']}"
    )] for p in products]
    rows.append([button("🔙 بازگشت", f"group_sub_view_{chat_id}")])
    await callback.message.edit_text("📦 محصول تمدید را انتخاب کن:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith("group_sub_applyrenew_"))
async def group_subscription_apply_renew(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    try:
        parts = callback.data.split("_")
        chat_id, product_id = int(parts[-2]), int(parts[-1])
        await renew_group_subscription(chat_id, product_id)
        item = await get_group_subscription(chat_id)
        await callback.message.edit_text(
            f"✅ اشتراک تمدید شد.\n\nگروه: {chat_id}\nمحصول: {item['product_name']}\nانقضا: {item['expires_at']}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [button("👁 جزئیات گروه", f"group_sub_view_{chat_id}")],
                [button("📋 فهرست گروه‌ها", "group_subscription_list")]
            ])
        )
        await callback.answer("تمدید انجام شد.")
    except (ValueError, TypeError):
        await callback.answer("اطلاعات تمدید نامعتبر است.", show_alert=True)
    except Exception:
        await callback.answer("خطا در تمدید؛ لاگ برنامه را بررسی کن.", show_alert=True)
        raise


@router.callback_query(F.data.startswith("group_sub_deactivate_"))
async def group_subscription_deactivate(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    try:
        chat_id = int(callback.data.rsplit("_", 1)[1])
        await deactivate_group_subscription(chat_id)
        item = await get_group_subscription(chat_id)
        await callback.message.edit_text(
            f"⛔ اشتراک گروه {chat_id} غیرفعال شد.\n\nمحصول: {item['product_name']}\nانقضا: {item['expires_at']}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [button("👁 جزئیات گروه", f"group_sub_view_{chat_id}")],
                [button("📋 فهرست گروه‌ها", "group_subscription_list")]
            ])
        )
        await callback.answer("اشتراک لغو شد.")
    except ValueError:
        await callback.answer("شناسه گروه نامعتبر است.", show_alert=True)


@router.callback_query(F.data.startswith("group_bot_toggle_"))
async def group_bot_toggle(callback: CallbackQuery):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    try:
        chat_id = int(callback.data.rsplit("_", 1)[1])
        current = await is_group_bot_enabled(chat_id)
        await set_group_bot_enabled(chat_id, not current)
        await group_subscription_view(callback)
    except (ValueError, TypeError):
        await callback.answer("شناسه گروه نامعتبر است.", show_alert=True)


@router.callback_query(F.data.startswith("group_owner_message_"))
async def group_owner_message_start(callback: CallbackQuery, state: FSMContext):
    if not await is_authorized_admin(callback.from_user.id):
        await callback.answer("⛔ دسترسی ندارید.", show_alert=True)
        return
    try:
        chat_id = int(callback.data.rsplit("_", 1)[1])
        item = await get_group_subscription(chat_id)
        if not item:
            await callback.answer("گروه پیدا نشد.", show_alert=True)
            return
        await state.clear()
        await state.update_data(owner_id=item["owner_id"], group_chat_id=chat_id)
        await state.set_state(GroupSubscriptionStates.waiting_for_owner_message)
        await callback.message.answer("متن پیام برای مالک گروه را ارسال کن؛ برای لغو /cancel را بفرست.")
        await callback.answer()
    except (ValueError, TypeError):
        await callback.answer("شناسه گروه نامعتبر است.", show_alert=True)


@router.message(GroupSubscriptionStates.waiting_for_owner_message)
async def group_owner_message_send(message: Message, state: FSMContext):
    if not await is_authorized_admin(message.from_user.id):
        return
    if not message.text:
        await message.answer("لطفاً متن پیام را ارسال کن.")
        return
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("ارسال پیام لغو شد.")
        return
    data = await state.get_data()
    try:
        await message.bot.send_message(data["owner_id"], message.text)
        await message.answer("پیام برای مالک گروه ارسال شد.")
    except Exception:
        await message.answer("ارسال پیام ممکن نشد؛ ممکن است مالک هنوز ربات را Start نکرده باشد.")
    await state.clear()


# =====================================
# OWNER: GROUP AI KEYS
# =====================================

def _owner_only(user_id: int) -> bool:
    return user_id == OWNER_ID


@router.callback_query(F.data == "ai_key_add")
async def ai_key_add_start(callback: CallbackQuery, state: FSMContext):
    if not _owner_only(callback.from_user.id):
        await callback.answer("⛔ فقط مالک اصلی مجاز است.", show_alert=True)
        return
    await state.clear()
    await state.set_state(GroupAIStates.waiting_for_chat_id)
    await callback.message.edit_text("🆔 شناسه عددی گروه را ارسال کن:\nمثال: -1001234567890", reply_markup=InlineKeyboardMarkup(inline_keyboard=[back_button("ai_menu")]))
    await callback.answer()


@router.message(GroupAIStates.waiting_for_chat_id)
async def ai_key_receive_chat_id(message: Message, state: FSMContext):
    if not _owner_only(message.from_user.id):
        await state.clear()
        return
    try:
        chat_id = int((message.text or "").strip())
        if chat_id >= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ شناسه گروه باید عددی و معمولاً با -100 شروع شود.")
        return
    await state.update_data(chat_id=chat_id)
    await state.set_state(GroupAIStates.waiting_for_api_key)
    await message.answer("🔑 کلید API را در همین گفت‌وگوی خصوصی ارسال کن.")


@router.message(GroupAIStates.waiting_for_api_key)
async def ai_key_receive_api_key(message: Message, state: FSMContext):
    if not _owner_only(message.from_user.id):
        await state.clear()
        return
    api_key = (message.text or "").strip()
    if not 15 <= len(api_key) <= 500:
        await message.answer("❌ فرمت کلید معتبر نیست.")
        return
    data = await state.get_data()
    await save_group_ai_key(data["chat_id"], api_key)
    await state.clear()
    await message.answer("✅ کلید گروه به‌صورت رمزنگاری‌شده ذخیره و فعال شد.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[back_button("ai_key_list")]))


@router.callback_query(F.data == "ai_key_list")
async def ai_key_list(callback: CallbackQuery):
    if not _owner_only(callback.from_user.id):
        await callback.answer("⛔ فقط مالک اصلی مجاز است.", show_alert=True)
        return
    rows = []
    for chat_id, model, enabled, updated_at in await get_all_group_ai_keys():
        rows.append([button(f"{'🟢' if enabled else '🔴'} {chat_id}", f"ai_key_view_{chat_id}")])
    rows.append([button("➕ ثبت کلید", "ai_key_add")])
    rows.append(back_button("ai_menu"))
    await callback.message.edit_text("📋 کلیدهای گروه\n\nگروه را انتخاب کن:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith("ai_key_view_"))
async def ai_key_view(callback: CallbackQuery):
    if not _owner_only(callback.from_user.id):
        await callback.answer("⛔ فقط مالک اصلی مجاز است.", show_alert=True)
        return
    chat_id = int(callback.data.rsplit("_", 1)[1])
    config = await get_group_ai_config(chat_id)
    if not config:
        await callback.answer("کلید پیدا نشد.", show_alert=True)
        return
    status = "فعال" if config["is_enabled"] else "غیرفعال"
    rows = [[button("🔴 غیرفعال‌کردن" if config["is_enabled"] else "🟢 فعال‌کردن", f"ai_key_toggle_{chat_id}")], [button("🗑 حذف کلید", f"ai_key_delete_{chat_id}")], back_button("ai_key_list")]
    await callback.message.edit_text(f"🤖 تنظیمات هوش مصنوعی گروه\n\n🆔 {chat_id}\n🧠 مدل: {config['model']}\n📌 وضعیت: {status}", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith("ai_key_toggle_"))
async def ai_key_toggle(callback: CallbackQuery):
    if not _owner_only(callback.from_user.id):
        await callback.answer("⛔ فقط مالک اصلی مجاز است.", show_alert=True)
        return
    chat_id = int(callback.data.rsplit("_", 1)[1])
    config = await get_group_ai_config(chat_id)
    if config:
        await set_group_ai_status(chat_id, not config["is_enabled"])
    await ai_key_view(callback)


@router.callback_query(F.data.startswith("ai_key_delete_"))
async def ai_key_delete(callback: CallbackQuery):
    if not _owner_only(callback.from_user.id):
        await callback.answer("⛔ فقط مالک اصلی مجاز است.", show_alert=True)
        return
    await delete_group_ai_key(int(callback.data.rsplit("_", 1)[1]))
    await ai_key_list(callback)


# =====================================
# OWNER: ADMIN MANAGEMENT
# =====================================

@router.callback_query(F.data == "admin_add_start")
async def admin_add_start(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("فقط مالک اصلی مجاز است.", show_alert=True)
        return
    await state.set_state(GroupSubscriptionStates.waiting_for_new_admin_id)
    await callback.message.edit_text("آیدی عددی ادمین جدید را ارسال کن. در ابتدا هیچ دسترسی‌ای فعال نخواهد بود.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[back_button("admins_menu")]))
    await callback.answer()

@router.message(GroupSubscriptionStates.waiting_for_new_admin_id)
async def admin_add_save(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    try:
        user_id = int(message.text.strip())
        if user_id <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("آیدی باید یک عدد صحیح مثبت باشد. دوباره ارسال کن:")
        return
    if user_id in ADMIN_IDS:
        await message.answer("این کاربر از قبل مالک اصلی است.")
        await state.clear()
        return
    await add_admin_user(user_id)
    await state.clear()
    await message.answer(f"✅ ادمین {user_id} ثبت شد.\n🔒 تمام دسترسی‌ها در ابتدا غیرفعال هستند.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button("🔐 تنظیم دسترسی‌ها", f"admin_permissions_{user_id}")],[button("🔙 بازگشت", "admins_menu")]]))

@router.callback_query(F.data == "admin_manage_list")
@router.callback_query(F.data == "admin_remove_list")
async def admin_manage_list(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("فقط مالک اصلی مجاز است.", show_alert=True)
        return
    ids = await get_admin_users()
    rows = [[button(f"👤 {uid}", f"admin_permissions_{uid}")] for uid in ids]
    rows += [[button("🔙 بازگشت", "admins_menu")]]
    await callback.message.edit_text("📋 ادمین‌ها\nبرای تنظیم دسترسی یا حذف، ادمین را انتخاب کن:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()

@router.callback_query(F.data.startswith("admin_permissions_"))
async def admin_permissions_view(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("فقط مالک اصلی مجاز است.", show_alert=True)
        return
    user_id = int(callback.data.rsplit("_", 1)[1])
    enabled = await get_admin_permissions(user_id)
    rows = []
    for key, label in PERMISSION_LABELS.items():
        mark = "🟢" if key in enabled else "⚪️"
        rows.append([button(f"{mark} {label}", f"admin_perm_toggle_{user_id}_{key}")])
    rows.append([button("🗑 حذف ادمین", f"admin_remove_{user_id}")])
    rows.append([button("🔙 فهرست ادمین‌ها", "admin_manage_list")])
    await callback.message.edit_text(f"🔐 دسترسی‌های ادمین {user_id}\n\n🟢 فعال | ⚪️ غیرفعال\nبرای تغییر وضعیت هر بخش روی آن بزن:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()

@router.callback_query(F.data.startswith("admin_perm_toggle_"))
async def admin_permission_toggle(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("فقط مالک اصلی مجاز است.", show_alert=True)
        return
    _, _, _, uid, key = callback.data.split("_", 4)
    uid = int(uid)
    current = await get_admin_permissions(uid)
    await set_admin_permission(uid, key, key not in current)
    enabled = await get_admin_permissions(uid)
    rows = []
    for permission_key, label in PERMISSION_LABELS.items():
        mark = "🟢" if permission_key in enabled else "⚪️"
        rows.append([button(f"{mark} {label}", f"admin_perm_toggle_{uid}_{permission_key}")])
    rows.append([button("🗑 حذف ادمین", f"admin_remove_{uid}")])
    rows.append([button("🔙 فهرست ادمین‌ها", "admin_manage_list")])
    await callback.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer("دسترسی به‌روزرسانی شد.")

@router.callback_query(F.data.startswith("admin_remove_"))
async def admin_remove(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("فقط مالک اصلی مجاز است.", show_alert=True)
        return
    user_id = int(callback.data.rsplit("_", 1)[1])
    await remove_admin_user(user_id)
    await callback.answer("ادمین حذف شد.", show_alert=True)
    ids = await get_admin_users()
    rows = [[button(f"👤 {uid}", f"admin_permissions_{uid}")] for uid in ids]
    rows.append([button("🔙 بازگشت", "admins_menu")])
    await callback.message.edit_text("📋 فهرست ادمین‌ها:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
