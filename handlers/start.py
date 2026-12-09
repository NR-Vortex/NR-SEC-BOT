
from aiogram import Router, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from aiogram.filters import CommandStart

from database.db import (
    add_user,
    get_setting,
    get_force_join_chats
)

router = Router()


# =====================================
# LINKS - EDIT THESE
# =====================================

SUPPORT_URL = "https://t.me/drirect"
SUPPORT_COMMANDS_URL = "https://t.me/+bzqpYnvNPkxmY2Y8"
SUPPORT_GROUP_URL = "https://t.me/+-H0Pg-apaS4wYWZk"


# =====================================
# TEXT HELPER
# =====================================

def format_user_text(text, user):
    return text.replace(
        "{first_name}",
        user.first_name or ""
    ).replace(
        "{username}",
        user.username or ""
    )


# =====================================
# MAIN USER KEYBOARD
# =====================================

async def main_menu_keyboard(bot):

    bot_info = await bot.get_me()
    bot_username = bot_info.username

    add_group_url = (
        f"https://t.me/{bot_username}?startgroup=true"
    )

    channel_url = await get_setting("bot_channel_url")
    if channel_url:
        channel_button = InlineKeyboardButton(
            text="📢 کانال ربات",
            url=channel_url
        )
    else:
        channel_button = InlineKeyboardButton(
            text="📢 کانال ربات",
            callback_data="user_channel_not_set"
        )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📚 آموزش ربات + تست",
                    callback_data="user_education"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🌙 درباره تیم ما",
                    callback_data="user_about"
                ),
                InlineKeyboardButton(
                    text="✨ امکانات بیشتر",
                    callback_data="user_features"
                )
            ],
            [
                channel_button,
                InlineKeyboardButton(
                    text="🎧 ارتباط با پشتیبانی",
                    callback_data="user_support"
                )
            ],
            [
                InlineKeyboardButton(
                    text="➕ افزودن ربات به گروه",
                    url=add_group_url
                )
            ]
        ]
    )


@router.callback_query(F.data == "user_channel_not_set")
async def user_channel_not_set(callback: CallbackQuery):
    await callback.answer(
        "لینک کانال هنوز توسط مدیریت تنظیم نشده است.",
        show_alert=True
    )


# =====================================
# FORCE JOIN CHECK
# =====================================

async def check_user_membership(bot, user_id):

    chats = await get_force_join_chats()
    not_joined = []

    for item in chats:

        chat_id = item[1]
        chat_title = item[2]
        invite_link = item[4]

        try:
            member = await bot.get_chat_member(
                chat_id=chat_id,
                user_id=user_id
            )

            is_member = (
                member.status in (
                    "creator",
                    "administrator",
                    "member"
                )
                or (
                    member.status == "restricted"
                    and getattr(member, "is_member", False)
                )
            )

            if not is_member:
                not_joined.append(
                    (chat_title, invite_link)
                )

        except Exception:
            not_joined.append(
                (chat_title, invite_link)
            )

    return not_joined


# =====================================
# FORCE JOIN KEYBOARD
# =====================================

def force_join_keyboard(not_joined):

    buttons = []

    for title, invite_link in not_joined:

        if invite_link:
            buttons.append([
                InlineKeyboardButton(
                    text=f"عضویت در {title[:30]}",
                    url=invite_link
                )
            ])

    buttons.append([
        InlineKeyboardButton(
            text="🔄 بررسی عضویت",
            callback_data="fj_check_membership"
        )
    ])

    return InlineKeyboardMarkup(
        inline_keyboard=buttons
    )


# =====================================
# MAIN MENU TEXT
# =====================================

async def get_main_menu_text(user):

    start_text = await get_setting("start_text")

    if start_text:
        return format_user_text(start_text, user)

    welcome_text = await get_setting("welcome_text")

    if welcome_text:
        return format_user_text(welcome_text, user)

    return (
        "💬 سلام و خوش آمدید!\n\n"
        "من ربات مدیریت حرفه‌ای گروه شما هستم 🫡\n"
        "با کمترین هزینه، بیشترین امنیت و بازدهی را تجربه کنید.\n\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "✨ تمایز من نسبت به سایر ربات‌ها:\n\n"
        "🤖 سیستم هوش مصنوعی (AI)\n"
        "🛡 سیستم TIG ضد ممبر دزد\n"
        "🚫 سیستم ABM ضد خیانت\n"
        "🔞 سیستم قدرتمند ضد پورن\n"
        "🔥 سیستم حرفه‌ای ضد تبچی و ضد مخدر\n\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "😀 امکانات ویژه من:\n\n"
        "✔ ضد اتک قدرتمند\n"
        "✔ ضد فیلتر پیشرفته\n"
        "✔ سرعت بی‌نظیر\n"
        "✔ انواع قفل‌های هوشمند\n"
        "✔ تنظیم دقیق دسترسی مدیران\n"
        "✔ پاکسازی خودکار و سریع پیام‌ها\n"
        "✔ سامانه تشخیص تبچی\n"
        "✔ قابلیت اد اجباری\n"
        "✔ بدون تبلیغات\n"
        "✔ آپتایم 99.9٪\n\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "🏆 درباره NR TEAM:\n\n"
        "• پشتیبانی حرفه‌ای و سریع\n"
        "• کدنویسی به‌روز و بهینه\n"
        "• امنیت شما، تخصص ماست\n\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "🤩 برنامه نویسی شده توسط NR TEAM 🤩"
    )


# =====================================
# SEND WELCOME
# =====================================

async def send_welcome(message: Message, bot):

    user = message.from_user

    await add_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name
    )

    text = await get_main_menu_text(user)
    keyboard = await main_menu_keyboard(bot)

    await message.answer(
        text,
        reply_markup=keyboard
    )


# =====================================
# PROCESS START
# =====================================

async def process_start(message: Message, bot):

    enabled = await get_setting("force_join_enabled")

    if enabled == "1":

        chats = await get_force_join_chats()

        if chats:

            not_joined = await check_user_membership(
                bot,
                message.from_user.id
            )

            if not_joined:

                custom_text = await get_setting(
                    "force_join_text"
                )

                await message.answer(
                    custom_text or (
                        "🔐 برای استفاده از ربات ابتدا "
                        "عضو کانال‌ها و گروه‌ها شو."
                    ),
                    reply_markup=force_join_keyboard(not_joined)
                )

                return

    await send_welcome(message, bot)


# =====================================
# START COMMAND
# =====================================

@router.message(CommandStart())
async def start_handler(message: Message, bot):

    await process_start(message, bot)


# =====================================
# CHECK MEMBERSHIP CALLBACK
# =====================================

@router.callback_query(
    F.data == "fj_check_membership"
)
async def check_membership_callback(
    callback: CallbackQuery,
    bot
):

    enabled = await get_setting("force_join_enabled")

    if enabled != "1":

        await callback.answer(
            "عضویت اجباری غیرفعال است."
        )

        await add_user(
            user_id=callback.from_user.id,
            username=callback.from_user.username,
            first_name=callback.from_user.first_name
        )

        text = await get_main_menu_text(
            callback.from_user
        )

        keyboard = await main_menu_keyboard(bot)

        await callback.message.edit_text(
            text,
            reply_markup=keyboard
        )

        return

    chats = await get_force_join_chats()

    if not chats:

        await callback.answer(
            "موردی برای عضویت ثبت نشده است."
        )
        return

    not_joined = await check_user_membership(
        bot,
        callback.from_user.id
    )

    if not_joined:

        await callback.answer(
            "❌ هنوز در همه کانال‌ها و گروه‌ها عضو نشده‌ای.",
            show_alert=True
        )

        custom_text = await get_setting(
            "force_join_text"
        )

        await callback.message.edit_text(
            custom_text or (
                "🔐 ابتدا در کانال‌ها و گروه‌ها عضو شو."
            ),
            reply_markup=force_join_keyboard(not_joined)
        )

        return

    await add_user(
        user_id=callback.from_user.id,
        username=callback.from_user.username,
        first_name=callback.from_user.first_name
    )

    text = await get_main_menu_text(callback.from_user)

    keyboard = await main_menu_keyboard(bot)

    await callback.message.edit_text(
        text,
        reply_markup=keyboard
    )

    await callback.answer(
        "✅ عضویت شما تأیید شد."
    )


# =====================================
# USER MENU PAGES
# =====================================

USER_MENU_PAGES = {

    "user_education": (
        "🌟 جهت تست این ربات لطفا به متن زیر توجه کنید !\n\n"
        "─┅━━ شرایط نصب ━━━━┅─\n\n"
        "▪️ مدت تست ربات 3 روز می باشد .\n\n"
        "▪️ تعداد اعضای گروه شما باید بیشتر از 50 باشد .\n\n"
        "▪️ در گروه خود از ربات رایگان و ربات سایر تیم‌ها استفاده نکنید "
        "و پیش از افزودن ربات آن را بیرون کنید .\n\n"
        "▪️ نصب در گروه‌های غیراخلاقی و شرط‌بندی و ... ممنوع است و درصورت "
        "افزودن ربات، از گروه خارج می‌شود .\n\n"
        "─┅━━ راهنمای نصب ━━━━┅─\n\n"
        "💬 ابتدا دکمه افزودن ربات را لمس کنید، سپس گروه مدنظر را انتخاب کنید .\n\n"
        "💬 جهت کارکرد صحیح قابلیت‌ها، ربات را با تمام دسترسی‌ها ادمین کنید .\n\n"
        "💬 پس از پایان عملیات نصب، دکمه افزودن هلپر پاکسازی را لمس نمایید ."
    ),

    "user_about": (
        "┈┅┅━┃درباره تیم ما┃━┅┅┈\n\n"
        "🤩 برنامه نویسی شده توسط NR TEAM .\n\n"
        "📃 تیم ما برترین ارائه دهنده خدمات مجازی با بالاترین کیفیت در سطح تلگرام می باشد .\n\n"
        "📃 ارائه خدماتی از قبیل ، ربات اختصاصی ، ضدلینک ، موزیک پلیر ، ربات سرگرمی و خدمات ممبر .\n\n\n"
        "┈┅┅━┃تالار افتخارات┃━┅┅┈\n\n"
        "🥇 اولین ارائه دهنده ربات ضدلینک موزیکال .\n\n"
        "🥇 ارائه بهترین پشتیبانی و خدمات پس از فروش .\n\n"
        "🥇 کدنویسی بروز و بهینه سورس کد .\n\n"
        "🤩 تضمین صددرصدی امنیت گروه با قفل پورن .\n\n"
        "🤩 سرور اختصاصی آلمان ، بیشترین سرعت .\n\n"
        "🤩 امنیت شما ، تخصص ماست .\n\n\n"
        "┈┅┅━┃وقتشه منو انتخاب کنی┃━┅┅┈"
    ),

    "user_features": (
        "┈┅┅━┃امکانات اصلی┃━┅┅┈\n\n"
        "🔞 سیستم قدرتمند ضدپورن\n"
        "💢 شناسایی اتوماتیک رسانه مستهجن\n\n"
        "⚠️ سیستم دقیق ضدخیانت ادمین ها\n"
        "🎧 قابلیت پخش موزیک و ویدیو در ویس چت\n\n"
        "🤖 سیستم قدرتمند ضد ربات های تبلیغگر\n"
        "🚀 پاکسازی پرسرعت پیام های گروه\n\n"
        "⌨️ پنل شیشه ای مدرن ضدکلیکر\n"
        "📈 آمارگیری دقیق کاربران و مدیران\n\n"
        "🗽 دارای سرگرمی های مختلف و مهیج\n"
        "🗿 بروزترین ربات حال حاضر تلگرام !\n\n"
        "┈┅┅━┃امکانات فرعی┃━┅┅┈\n\n"
        "📊 آمارگیری روزانه ، هفتگی و ماهانه .\n"
        "💡 رابط کاربرپسند و دستورات آسان\n\n"
        "⚙️ اد اجباری و عضویت اجباری گروه\n"
        "🪧 خوشامدگویی پیشرفته\n\n"
        "⛔️ ضداسپم و پیام رگباری\n"
        "⏱️ قفل خودکار و قفل خودکار رسانه\n\n"
        "♻️ پاکسازی خودکار پیام های گروه\n"
        "⏳ لیمیت پیام کاربران\n\n"
        "🗃 رسانه موقت کاربران\n"
        "👤 تنظیم دسترسی دقیق مدیران\n\n"
        "و سایر قابلیت های کاربردی ...\n\n\n"
        "┈┅━━━━┅┈ ┈┅━━━━┅┈"
    )
}


# =====================================
# SUPPORT MENU
# =====================================

@router.callback_query(F.data == "user_support")
async def user_support_menu(callback: CallbackQuery):
    text = (
        "🧑🏻‍🔧 کاربر عزیز اگر ریپورت هستید "
        "می توانید از ربات پیامرسان ما استفاده کنید."
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📞 ارتباط مستقیم", url=SUPPORT_URL)],
            [InlineKeyboardButton(text="🎫 تیکت", callback_data="support_ticket")],
            [InlineKeyboardButton(text="📢 کانال دستورات", url=SUPPORT_COMMANDS_URL)],
            [InlineKeyboardButton(text="👥 گروه پشتیبانی", url=SUPPORT_GROUP_URL)],
            [InlineKeyboardButton(text="🔙 بازگشت به منوی اصلی", callback_data="user_main_menu")]
        ]
    )

    await callback.message.edit_text(text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.in_({"support_commands", "support_group"}))
async def support_not_configured(callback: CallbackQuery):
    await callback.answer("این بخش هنوز تنظیم نشده است.", show_alert=True)


# =====================================
# SHOW USER MENU PAGES
# =====================================

@router.callback_query(
    F.data.in_(set(USER_MENU_PAGES.keys()))
)
async def show_user_menu_page(
    callback: CallbackQuery,
    bot
):

    text = USER_MENU_PAGES[callback.data]

    buttons = []
    if callback.data == "user_education":
        bot_info = await bot.get_me()
        buttons.append([
            InlineKeyboardButton(
                text="➕ افزودن ربات به گروه",
                url=f"https://t.me/{bot_info.username}?startgroup=true"
            )
        ])
    buttons.append([
        InlineKeyboardButton(
            text="🔙 بازگشت به منوی اصلی",
            callback_data="user_main_menu"
        )
    ])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.edit_text(
        text,
        reply_markup=keyboard
    )

    await callback.answer()


# =====================================
# BACK TO USER MAIN MENU
# =====================================

@router.callback_query(
    F.data == "user_main_menu"
)
async def back_to_user_main_menu(
    callback: CallbackQuery,
    bot
):

    text = await get_main_menu_text(
        callback.from_user
    )

    keyboard = await main_menu_keyboard(bot)

    await callback.message.edit_text(
        text,
        reply_markup=keyboard
    )

    await callback.answer()
