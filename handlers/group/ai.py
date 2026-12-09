import logging
from datetime import datetime, timezone
import aiohttp
from aiogram import Router, F, Bot
from aiogram.types import Message
from config.settings import AI_API_URL
from database.db import get_group_ai_config, get_group_subscription, is_group_bot_enabled

router = Router()
logger = logging.getLogger(__name__)

def subscription_is_active(subscription):
    if not subscription or not subscription.get("is_active"):
        return False
    try:
        expiry = datetime.fromisoformat(subscription["expires_at"])
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        return expiry > datetime.now(timezone.utc)
    except (ValueError, TypeError, KeyError):
        return False

def has_ai_feature(subscription):
    features = (subscription or {}).get("features") or {}
    return isinstance(features, dict) and features.get("ai") is True

async def is_ai_triggered(message: Message, bot_info) -> bool:
    replied = message.reply_to_message
    if replied and replied.from_user and replied.from_user.id == bot_info.id:
        return True
    if not bot_info.username:
        return False
    for entity in message.entities or []:
        if entity.type == "mention" and entity.extract_from(message.text).lower() == f"@{bot_info.username}".lower():
            return True
        if entity.type == "text_mention" and entity.user and entity.user.id == bot_info.id:
            return True
    return False

@router.message(F.chat.type.in_({"group", "supergroup"}), F.text)
async def group_ai_reply(message: Message, bot: Bot):
    text = (message.text or "").strip()
    if not text or text.startswith(("/", "!")):
        return
    try:
        bot_info = await bot.get_me()
        if not await is_ai_triggered(message, bot_info) or not await is_group_bot_enabled(message.chat.id):
            return
        subscription = await get_group_subscription(message.chat.id)
        if not subscription_is_active(subscription) or not has_ai_feature(subscription):
            return
        config = await get_group_ai_config(message.chat.id)
        if not config or not config.get("is_enabled") or not config.get("api_key"):
            return
        if bot_info.username:
            text = text.replace(f"@{bot_info.username}", "").strip()
        if not text:
            return
        payload = {"model": config["model"], "messages": [{"role": "system", "content": "تو دستیار هوشمند ربات NR SEC BOT هستی. به زبان کاربر، کوتاه و دقیق پاسخ بده."}, {"role": "user", "content": text}], "temperature": 0.4, "max_tokens": 1200}
        headers = {"Authorization": f"Bearer {config['api_key']}", "Content-Type": "application/json"}
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45)) as session:
            async with session.post(AI_API_URL, json=payload, headers=headers) as response:
                if response.status != 200:
                    logger.warning("AI API returned HTTP %s for group %s", response.status, message.chat.id)
                    return
                data = await response.json()
        answer = data.get("choices", [{}])[0].get("message", {}).get("content")
        if isinstance(answer, str) and answer.strip():
            await message.reply(answer.strip()[:4096])
    except aiohttp.ClientError:
        logger.exception("AI network error in group %s", message.chat.id)
    except Exception:
        logger.exception("AI processing error in group %s", message.chat.id)
