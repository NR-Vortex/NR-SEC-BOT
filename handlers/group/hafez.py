from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message, BufferedInputFile
from utils.hafez_fal import create_hafez_image

router = Router()


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "فال")
async def hafez_fal_handler(message: Message):
    status = await message.answer("🔮 در حال گرفتن فال حافظ...")
    try:
        image = await create_hafez_image()
        await message.answer_photo(BufferedInputFile(image.getvalue(), filename="hafez_fal.jpg"), caption="🌹 فال حافظ شما\n\nبه نیت خودت فال بگیر و به دلت گوش کن.")
        await status.delete()
    except Exception:
        await status.edit_text("❌ دریافت فال با مشکل مواجه شد. کمی بعد دوباره امتحان کن.")
