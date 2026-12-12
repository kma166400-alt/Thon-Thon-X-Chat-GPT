from datetime import datetime
import io
import logging
import os
import re
import threading
import time
from zoneinfo import ZoneInfo
from flask import Flask
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
import telebot
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup
from groq import Groq

logging.getLogger("werkzeug").disabled = True

BOT_TOKEN = "9151692862:AAE99HgZPaqHPd2DCVejvQ1kuSMgjKqjrsE"
GROQ_API_KEY = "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"

bot = telebot.TeleBot(BOT_TOKEN)
groq_client = Groq(api_key=GROQ_API_KEY)

app = Flask(__name__)
user_photos = {}


@app.route("/")
def home():
    return "Thon Thon is running!"


def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


def get_mm_now():
    return datetime.now(ZoneInfo("Asia/Yangon"))


def get_mm_date():
    return get_mm_now().strftime("%Y-%m-%d (%I:%M %p)")


def get_available_model():
    preferred = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "gemma2-9b-it",
    ]
    models_resp = groq_client.models.list()
    available_ids = [
        m.id
        for m in models_resp.data
        if "whisper" not in m.id.lower()
        and "orpheus" not in m.id.lower()
        and "guard" not in m.id.lower()
        and "safeguard" not in m.id.lower()
        and "allam" not in m.id.lower()
    ]
    for p in preferred:
        if p in available_ids:
            return p
    if available_ids:
        return available_ids[0]
    raise RuntimeError("No chat models available on this Groq API key.")


SYSTEM_PROMPT = (
    "မင်းရဲ့ နာမည်က Thon Thon ဖြစ်တယ်။ မင်းကိုယ်မင်း ChatGPT သို့မဟုတ် OpenAI လို့ "
    "ဘယ်တော့မှ မပြောရ။ မင်းရဲ့ Owner နဲ့ ဖန်တီးရှင်က 'ယဖ' ဖြစ်ပြီး သူ့ကို ရင်းနှီးနွေးထွေးစွာ "
    "ကူညီပါ။ အဖြေများကို မြန်မာဘာသာဖြင့် စာလုံးပေါင်းမှန်မှန်၊  ကဲ့သို့ အမှားသင်္ကေတများ "
    "လုံးဝမပါဘဲ၊ အချက်အလက်ပြတ်သားစွာ တိုတိုရှင်းရှင်း ရေးပါ။"
)


def clean_text(text: str) -> str:
    return text.replace("\ufffd", "").strip()


def ask_ai(prompt_text: str) -> str:
    model_name = get_available_model()
    chat_completion = groq_client.chat.completions.create(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt_text},
        ],
        model=model_name,
        temperature=0.5,
    )
    return clean_text(chat_completion.choices[0].message.content)


def extract_channel_target(text: str):
    text = text.strip()
    m_url = re.search(r"(?:https?://)?t\.me/([A-Za-z0-9_]+)/?", text)
    if m_url:
        uname = m_url.group(1)
        if uname.startswith("+") or uname.lower() == "joinchat":
            return None
        return f"@{uname}"
    m_at = re.search(r"@([A-Za-z0-9_]{3,})", text)
    if m_at:
        return f"@{m_at.group(1)}"
    return None


def make_info_card(date_str: str, title_en: str, subtitle_en: str = "THON THON HUB") -> bytes:
    w, h = 1080, 608
    card = Image.new("RGB", (w, h), (16, 22, 36))
    draw = ImageDraw.Draw(card)

    draw.rectangle([0, 0, w, 18], fill=(0, 200, 180))
    draw.rectangle([0, h - 18, w, h], fill=(255, 110, 64))
    draw.rectangle([50, 70, w - 50, h - 70], outline=(80, 105, 150), width=3)

    font = ImageFont.load_default()
    draw.text((90, 120), subtitle_en, fill=(0, 220, 190), font=font)
    draw.text((90, 185), title_en, fill=(255, 255, 255), font=font)
    draw.text((90, 250), f"DATE: {date_str}", fill=(255, 210, 90), font=font)
    draw.text((90, 315), "OWNER: YAFA", fill=(210, 225, 245), font=font)

    out = io.BytesIO()
    card.save(out, format="JPEG", quality=92)
    out.seek(0)
    return out.read()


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


def get_section_text(section_key: str, now_str: str) -> str:
    if section_key == "mm_news":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် မြန်မာသတင်း ခြုံငုံချက်ကို အချက် ၃ ချက်ဖြင့် တိုတိုရှင်းရှင်း ရေးပါ။ "
            f"Live feed မချိတ်ထားသေးကြောင်း ၁ ကြောင်း ထည့်ပြောပါ။"
        )
    if section_key == "world_news":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် ကမ္ဘာ့သတင်း ခြုံငုံချက်ကို အချက် ၃ ချက်ဖြင့် တိုတိုရှင်းရှင်း ရေးပါ။"
        )
    if section_key == "tt_trend":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် TT trending video idea ၃ ခုနှင့် hook စာသားတိုများကို ရှင်းလင်းစွာ ရေးပါ။"
        )
    if section_key == "game_news":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် Game သတင်းနှင့် tip ၃ ချက်ကို ရှင်းလင်းစွာ ရေးပါ။"
        )
    if section_key == "football":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် ဘောလုံးပွဲ ကစားမယ့်အချိန် schedule format နှင့် "
            f"နိုင်သွားတဲ့အသင်း/ရလဒ် format ကို တိုတိုရှင်းရှင်း ရေးပါ။ Live sports API မချိတ်ထားကြောင်း ပြောပါ။"
        )
    if section_key == "fuel_price":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် စက်သုံးဆီဈေး (92, 95, Diesel, Premium Diesel) စစ်ဆေးပုံနှင့် "
            f"သတိပြုရမယ့်အချက်များကို တိုတိုရှင်းရှင်း ရေးပါ။ Live API မချိတ်ထားကြောင်း ပြောပါ။"
        )
    if section_key == "gold_price":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် ရွှေဈေး စစ်ဆေးပုံနှင့် အဝယ်/အရောင်း သတိပြုရမယ့်အချက်များကို "
            f"တိုတိုရှင်းရှင်း ရေးပါ။ Live API မချိတ်ထားကြောင်း ပြောပါ။"
        )
    if section_key == "fx_rate":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် ကမ္ဘာ့ငွေဈေး (USD, EUR, SGD, THB) ကြည့်ရှုပုံနှင့် "
            f"သတိပြုရမယ့်အချက်များကို တိုတိုရှင်းရှင်း ရေးပါ။ Live API မချိတ်ထားကြောင်း ပြောပါ။"
        )
    if section_key == "lottery_2d3d":
        return ask_ai(
            f"ရက်စွဲ {now_str} အတွက် 2D / 3D ထွက်ဂဏန်းကို ကြိုတင်အတိအကျ ခန့်မှန်းတွက်ချက်ပေး၍ မရကြောင်း "
            f"ပွင့်လင်းစွာ ရှင်းပြပါ။ ထို့နောက် 2D/3D calculation/number tracking format နမူနာနှင့် "
            f"နေ့စဉ်/ပုံမှန် ထွက်ချိန်စစ်ဆေးပုံကို ရှင်းလင်းစွာ ရေးပြပါ။"
        )
    return ""


def publish_all_to_channel(channel_target: str):
    now_str = get_mm_date()
    items = [
        ("mm_news", "📰 [1/9] ဒီနေ့ မြန်မာသတင်း", "MYANMAR NEWS", True),
        ("world_news", "🌍 [2/9] ကမ္ဘာ့သတင်း", "WORLD NEWS", False),
        ("tt_trend", "🎵 [3/9] TT Trending Video", "TT TRENDS", False),
        ("game_news", "🎮 [4/9] Game သတင်းများ", "GAME NEWS", False),
        ("football", "⚽ [5/9] ဘောလုံးပွဲ Schedule & ရလဒ်", "FOOTBALL", False),
        ("fuel_price", "⛽ [6/9] ဆီဈေး", "FUEL PRICE", False),
        ("gold_price", "🥇 [7/9] ရွှေဈေး", "GOLD PRICE", False),
        ("fx_rate", "💱 [8/9] ကမ္ဘာ့ငွေဈေး", "FX RATES", False),
        ("lottery_2d3d", "🔢 [9/9] 2D / 3D Format & အချက်အလက်", "2D 3D INFO", True),
    ]

    for idx, (key, label, card_title, with_photo) in enumerate(items):
        content = get_section_text(key, now_str)
        if with_photo:
            card_bytes = make_info_card(now_str, card_title)
            bot.send_photo(
                channel_target,
                card_bytes,
                caption=f"{label}\n📅 {now_str}\n{content[:750]}",
            )
        else:
            bot.send_message(
                channel_target,
                f"{label}\n📅 {now_str}\n\n{content}",
            )
        if idx < len(items) - 1:
            time.sleep(6)


def main_menu_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("📰 မြန်မာသတင်း", callback_data="hub_mm_news"),
        InlineKeyboardButton("🌍 ကမ္ဘာ့သတင်း", callback_data="hub_world_news"),
        InlineKeyboardButton("🎵 TT Trending", callback_data="hub_tt_trend"),
        InlineKeyboardButton("🎮 Game သတင်း", callback_data="hub_game_news"),
        InlineKeyboardButton("⚽ ဘောလုံးပွဲ", callback_data="hub_football"),
        InlineKeyboardButton("⛽ ဆီဈေး", callback_data="hub_fuel_price"),
        InlineKeyboardButton("🥇 ရွှေဈေး", callback_data="hub_gold_price"),
        InlineKeyboardButton("💱 ကမ္ဘာ့ငွေဈေး", callback_data="hub_fx_rate"),
        InlineKeyboardButton("🔢 2D / 3D Info", callback_data="hub_2d3d"),
    )
    return kb


@bot.message_handler(commands=["start", "help", "menu"])
def send_welcome(message):
    bot.send_message(
        message.chat.id,
        "မင်္ဂလာပါ ယဖ! ကျွန်မက Thon Thon ပါ။\n"
        "• Channel link (@channel သို့မဟုတ် t.me/channel) ပို့ပေးရင် ကဏ္ဍ ၉ ခုစလုံး Channel ထဲ တင်ပေးပါ့မယ်။\n"
        "• အောက်က ခလုတ်တွေကို နှိပ်ပြီးလည်း တစ်ခုချင်း ကြည့်လို့ရပါတယ်ရှင့်။\n"
        "• ပုံတစ်ပုံ ပို့ပြီး Edit နာမည် ရေးပို့ရင်လည်း ပုံထုတ်ပေးပါ့မယ်။",
        reply_markup=main_menu_keyboard(),
    )


@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    bot.answer_callback_query(call.id)
    now_str = get_mm_date()
    try:
        if call.data == "hub_mm_news":
            card_bytes = make_info_card(now_str, "MYANMAR NEWS")
            summary = get_section_text("mm_news", now_str)
            bot.send_photo(
                call.message.chat.id,
                card_bytes,
                caption=f"📅 ရက်စွဲ: {now_str}\n{summary[:850]}",
                reply_markup=main_menu_keyboard(),
            )
            return

        if call.data == "hub_2d3d":
            card_bytes = make_info_card(now_str, "2D 3D INFO")
            summary = get_section_text("lottery_2d3d", now_str)
            bot.send_photo(
                call.message.chat.id,
                card_bytes,
                caption=f"📅 ရက်စွဲ: {now_str}\n{summary[:850]}",
                reply_markup=main_menu_keyboard(),
            )
            return

        mapping = {
            "hub_world_news": "world_news",
            "hub_tt_trend": "tt_trend",
            "hub_game_news": "game_news",
            "hub_football": "football",
            "hub_fuel_price": "fuel_price",
            "hub_gold_price": "gold_price",
            "hub_fx_rate": "fx_rate",
        }
        key = mapping.get(call.data)
        if key:
            reply = get_section_text(key, now_str)
            bot.send_message(call.message.chat.id, reply, reply_markup=main_menu_keyboard())
    except Exception as e:
        bot.send_message(call.message.chat.id, f"Error: {e}", reply_markup=main_menu_keyboard())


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
                reply_markup=main_menu_keyboard(),
            )
            return
        except Exception as e:
            bot.reply_to(message, f"ပုံပြင်ဆင်ရာမှာ Error တက်သွားပါတယ်: {e}")
            return

    if "t.me/+" in text or "joinchat" in text.lower():
        bot.reply_to(
            message,
            "ဒါက Private Invite Link ဖြစ်နေလို့ Bot က Channel ကို တိုက်ရိုက် ရှာမရသေးပါဘူး ယဖ။\n"
            "Channel ကို ခဏ Public ပြောင်းပြီး `@channelusername` သို့မဟုတ် `https://t.me/channelusername` ပို့ပေးပါရှင့်။",
            reply_markup=main_menu_keyboard(),
        )
        return

    channel_target = extract_channel_target(text)
    if channel_target:
        bot.reply_to(
            message,
            f"ပို့ပေးတဲ့ Channel ({channel_target}) ထဲမှာ ကဏ္ဍ ၉ ခုစလုံးကို အခု တင်ပေးနေပါပြီ ယဖ...",
        )
        try:
            publish_all_to_channel(channel_target)
            bot.send_message(
                message.chat.id,
                f"✅ {channel_target} ထဲမှာ ၉ ခုစလုံး တင်ပြီးသွားပါပြီ ယဖ!",
                reply_markup=main_menu_keyboard(),
            )
        except Exception as e:
            bot.send_message(
                message.chat.id,
                f"Channel ထဲ တင်ရာမှာ Error တက်သွားပါတယ်: {e}",
                reply_markup=main_menu_keyboard(),
            )
        return

    try:
        reply = ask_ai(text)
        bot.reply_to(message, reply, reply_markup=main_menu_keyboard())
    except Exception as e:
        bot.reply_to(message, f"Error: {e}")


if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
