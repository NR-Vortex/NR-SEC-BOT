from aiogram import BaseMiddleware
from config.commands import find_command, normalize_text

class CommandAliasMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        text = getattr(event, "text", None)
        if text:
            result = find_command(text)
            data["normalized_command"] = result[1] if result else normalize_text(text)
        return await handler(event, data)
