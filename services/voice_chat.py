import os
import secrets
from telethon import TelegramClient, functions, types
from telethon.errors import ChatAdminRequiredError, GroupcallAlreadyStartedError
from config.settings import API_ID, API_HASH, ASSISTANT_SESSION
from database.call_stats import start_call

os.makedirs(os.path.dirname(ASSISTANT_SESSION) or ".", exist_ok=True)
assistant = None


async def start_assistant_tracker():
    if not API_ID or not API_HASH:
        return False
    global assistant
    if assistant is None:
        assistant = TelegramClient(ASSISTANT_SESSION, API_ID, API_HASH)
    if not assistant.is_connected():
        await assistant.connect()
    if not await assistant.is_user_authorized():
        return False
    from services.call_tracker import setup_call_tracker
    setup_call_tracker(assistant)
    return True


async def start_voice_chat(chat_id: int, title: str = "Voice Chat"):
    if not API_ID or not API_HASH:
        return {"success": False, "message": "API_ID و API_HASH در تنظیمات ثبت نشده‌اند."}
    global assistant
    if assistant is None:
        assistant = TelegramClient(ASSISTANT_SESSION, API_ID, API_HASH)
    if not assistant.is_connected():
        await assistant.connect()
    if not await assistant.is_user_authorized():
        return {"success": False, "message": "اکانت کمکی وارد نشده است؛ assistant_login.py را اجرا کنید."}
    try:
        result = await assistant(functions.phone.CreateGroupCallRequest(
            peer=await assistant.get_input_entity(chat_id),
            random_id=secrets.randbits(31), title=title
        ))
    except GroupcallAlreadyStartedError:
        return {"success": False, "message": "از قبل یک کال فعال در گروه وجود دارد."}
    except ChatAdminRequiredError:
        return {"success": False, "message": "اکانت کمکی باید مدیر گروه و دارای دسترسی مدیریت تماس باشد."}
    for update in getattr(result, "updates", []):
        if isinstance(update, types.UpdateGroupCall) and isinstance(update.call, types.GroupCall):
            await start_call(chat_id, update.call.id, getattr(update.call, "access_hash", None))
            return {"success": True, "call_id": update.call.id, "message": "کال گروه با موفقیت ایجاد شد."}
    return {"success": False, "message": "پاسخ ایجاد کال از تلگرام دریافت نشد."}
