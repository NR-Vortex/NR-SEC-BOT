import aiohttp
from utils.fal_image import fal_to_image

API_URL = "https://pq.arsamadineh.ir/api/quotes/hafez?random=true&limit=1"


async def get_hafez_fal():
    try:
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(API_URL) as response:
                if response.status != 200:
                    return None
                data = await response.json()
        if not data.get("success") or not data.get("data"):
            return None
        poem = data["data"][0]
        text = (poem.get("text_persian") or "").strip()
        if not text:
            return None
        return ("🔮 *فال حافظ*\n\n"
                f"📜 {text}\n\n"
                f"✍️ شاعر: {poem.get('poet', 'حافظ شیرازی')}\n"
                f"📚 منبع: {poem.get('source', 'دیوان حافظ')}\n\n"
                "🌹 امیدوارم نیتت خیر و دلت شاد باشد.")
    except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, IndexError):
        return None


async def get_hafez():
    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(API_URL) as response:
            response.raise_for_status()
            data = await response.json()
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        data = data["data"][0] if data["data"] else {}
    if not isinstance(data, dict):
        raise ValueError("ساختار پاسخ فال نامعتبر است.")
    poem = (data.get("text_persian") or data.get("text") or data.get("poem") or data.get("quote") or "").strip()
    interpretation = (data.get("interpretation") or data.get("meaning") or "به نیت خود امیدوار باش و با آرامش تصمیم بگیر؛ گشایش و خبرهای خوب در راه است.").strip()
    if not poem:
        raise ValueError("شعر در پاسخ سرویس پیدا نشد.")
    return poem, interpretation


async def create_hafez_image():
    poem, interpretation = await get_hafez()
    return fal_to_image(f"{poem}\n\nتعبیر:\n{interpretation}")
