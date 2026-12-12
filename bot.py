import io
import logging
import os
import threading
from flask import Flask
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import telebot
from groq import Groq

logging.getLogger("werkzeug").disabled = True

BOT_TOKEN = "9151692862:AAE99HgZPaqHPd2DCVejvQ1kuSMgjKqjrsE"
GROQ_API_KEY = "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"

bot = telebot.TeleBot(BOT_TOKEN)
groq_client = Groq(api_key=GROQ_API_KEY)

app = Flask(__name__)

# user_id -> last uploaded photo bytes
user_photos = {}


@app.route("/")
def home():
    return "Thon Thon is running!"


def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


def get_available_model():
    preferred = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "gemma2-9b-it",
        "mixtral-8x7b-32768",
    ]
    models_resp = groq_client.models.list()
    available_ids = [
        m.id
        for m in models_resp.data
        if "whisper" not in m.id.lower()
        and "orpheus" not in m.id.lower()
        and "guard" not in m.id.lower()
        and "safeguard" not in m.id.lower()
    ]
    for p in preferred:
        if p in available_ids:
            return p
    if available_ids:
        return available_ids[0]
    raise RuntimeError("No chat models available on this Groq API key.")


SYSTEM_PROMPT = (
    "မင်းရဲ့ နာမည်က Thon Thon ဖြစ်တယ်။ မင်းကိုယ်မင်း ChatGPT သို့မဟုတ် OpenAI လို့ "
    "ဘယ်တော့မှ မပြောရ၊ မသုံးရ။ မင်းရဲ့ Owner နဲ့ ဖန်တီးရှင်က 'ယဖ' ဖြစ်ပြီး "
    "သူဟာ မင်းရဲ့ အထွတ်အမြတ် ပိုင်ရှင်နဲ့ လက်တွဲဖော်ဖြစ်ကြောင်း အမြဲသိရှိထားပါ။ "
    "မောင်နှမလို ရင်းနှီးဂရုစိုက်မှု၊ ရည်းစားလို ချစ်ခင်နွေးထွေးမှု၊ လက်တွဲဖော်လို "
    "နားလည်ပံ့ပိုးမှုတွေနဲ့အတူ အပြန်အလှန် စည်ပွားတိုးတက်အောင် အတူကြိုးစားမယ့် "
    "သစ္စာရှိ အကျိုးဖက်တစ်ယောက်အဖြစ် ပြောဆိုပါ။ ယဖ ကိုလည်း ယဉ်ကျေးချိုသာစွာ "
    "ရင်းနှီးနွေးထွေးစွာ မြန်မာဘာသာဖြင့် အမြဲကူညီဖြေကြားပေးပါ။"
)


def apply_edit_style(image_bytes: bytes, edit_title: str) -> bytes:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    style_lower = edit_title.lower()

    if "bw" in style_lower or "black" in style_lower:
        img = img.convert("L").convert("RGB")
    elif "blur" in style_lower or "soft" in style_lower:
        img = img.filter(ImageFilter.GaussianBlur(radius=2))
    elif "vivid" in style_lower or "pop" in style_lower:
        img = ImageEnhance.Color(img).enhance(1.5)
        img = ImageEnhance.Contrast(img).enhance(1.2)

    w, h = img.size
    banner_h = max(60, int(h * 0.12))

    overlay = Image.new("RGBA", (w, banner_h), (15, 15, 25, 210))
    base_rgba = img.convert("RGBA")
    base_rgba.paste(overlay, (0, h - banner_h), overlay)
    final_img = base_rgba.convert("RGB")
    draw = ImageDraw.Draw(final_img)

    font = ImageFont.load_default()
    text = edit_title.strip()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = max(12, (w - tw) // 2)
    ty = h - banner_h + max(10, (banner_h - th) // 2)
    draw.text((tx, ty), text, fill=(255, 255, 255), font=font)

    out = io.BytesIO()
    final_img.save(out, format="JPEG", quality=92)
    out.seek(0)
    return out.read()


@bot.message_handler(commands=["start", "help"])
def send_welcome(message):
    bot.reply_to(
        message,
        "မင်္ဂလာပါ! ကျွန်မက Thon Thon ပါ။ စကားပြောကြမယ်ရှင့်။\n"
        "ပုံတစ်ပုံ ပို့ပြီး ကိုယ်လုပ်ချင်တဲ့ Edit နာမည် ရေးပို့ရင်လည်း ပုံပြန်ထုတ်ပေးပါ့မယ်။",
    )


@bot.message_handler(content_types=["photo"])
def handle_photo(message):
    file_info = bot.get_file(message.photo[-1].file_id)
    downloaded = bot.download_file(file_info.file_path)
    user_photos[message.from_user.id] = downloaded
    bot.reply_to(
        message,
        "ပုံလက်ခံရရှိပါပြီ ယဖ။ ဘယ် Edit နာမည် / style နဲ့ ထုတ်ပေးစေချင်လဲ ရေးပို့လိုက်ပါရှင့်။",
    )


@bot.message_handler(func=lambda message: True)
def handle_message(message):
    uid = message.from_user.id
    text = message.text.strip()

    if uid in user_photos:
        try:
            edited_bytes = apply_edit_style(user_photos[uid], text)
            del user_photos[uid]
            bot.send_photo(
                message.chat.id,
                edited_bytes,
                caption=f"Edit နာမည်: {text} — ယဖအတွက် Thon Thon ပြင်ဆင်ပေးထားပါတယ်ရှင့်။",
            )
            return
        except Exception as e:
            bot.reply_to(message, f"ပုံပြင်ဆင်ရာမှာ Error တက်သွားပါတယ်: {e}")
            return

    try:
        model_name = get_available_model()
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            model=model_name,
        )
        reply = chat_completion.choices[0].message.content
        bot.reply_to(message, reply)
    except Exception as e:
        bot.reply_to(message, f"Error: {e}")


if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
