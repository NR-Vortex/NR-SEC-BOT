from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

FONT = r"C:\Windows\Fonts\arabtype.ttf"


def rtl(text):
    return get_display(arabic_reshaper.reshape(text))


def fal_to_image(text: str) -> BytesIO:
    font = ImageFont.truetype(FONT, 30)
    small_font = ImageFont.truetype(FONT, 23)
    title_font = ImageFont.truetype(FONT, 38)
    lines = [line.replace("*", "").strip() for line in text.splitlines()
             if line.strip() and not line.startswith(("🔮", "📜", "✍️", "📚", "🌹"))]
    # هر بیت دو مصراع دارد؛ برای نزدیک شدن به قالب نمونه، مصراع‌ها در دو ستون می‌آیند.
    cleaned = []
    for line in lines:
        if " - " in line:
            cleaned.extend(part.strip() for part in line.split(" - ", 1))
        else:
            cleaned.append(line)
    # اندازه هر ستون متناسب با بلندترین مصراع تعیین می‌شود.
    midpoint = (len(cleaned) + 1) // 2
    right_col, left_col = cleaned[:midpoint], cleaned[midpoint:]
    rows = max(len(right_col), len(left_col))
    widths = [font.getbbox(rtl(line))[2] for line in cleaned if line]
    column_width = max(390, min(720, max(widths, default=390) + 70))
    width = column_width * 2 + 150
    height = 170 + rows * 56 + 190
    image = Image.new("RGB", (width, max(700, height)), (231, 237, 252))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((28, 28, width - 28, height - 28), radius=24, fill=(231, 237, 252), outline=(199, 210, 235), width=2)
    draw.text((width // 2, 72), rtl("فال حافظ"), font=title_font, fill=(18, 45, 91), anchor="ma")
    y = 140
    for index in range(rows):
        if index < len(right_col):
            draw.text((width - 85, y), rtl(right_col[index]), font=font, fill=(12, 35, 78), anchor="ra")
        if index < len(left_col):
            draw.text((column_width + 40, y), rtl(left_col[index]), font=font, fill=(12, 35, 78), anchor="ra")
        y += 52
    draw.text((width - 85, y + 22), rtl("تعبیر :"), font=title_font, fill=(20, 54, 112), anchor="ra")
    interpretation = "نیتت خیر است؛ با امید و آرامش قدم بردار. خبرهای خوب و گشایش در راه است."
    draw.text((width - 85, y + 78), rtl(interpretation), font=small_font, fill=(35, 48, 75), anchor="ra")
    output = BytesIO()
    output.name = "hafez_fal.png"
    image.save(output, format="PNG")
    output.seek(0)
    return output
