from datetime import datetime
import io
import logging
import os
import re
import threading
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


def get_mm_date():
    now_mm = datetime.now(ZoneInfo("Asia/Yangon"))
    return now_mm.strftime("%Y-%m-%d (%I:%M %p)")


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


def ask_ai(prompt_text: str) -> str:
    model_name = get_available_model()
    chat_completion = groq_client.chat.completions.create(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt_text},
        ],
        model=model_name,
    )
    return chat_completion.choices[0].message.content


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


def make_news_card(date_str: str, title_en: str = "MYANMAR DAILY NEWS") -> bytes:
    w, h = 1080, 608
    card = Image.new("RGB", (w, h), (18, 22, 38))
    draw = ImageDraw.Draw(card)

    draw.rectangle([0, 0, w, 18], fill=(0, 200, 180))
    draw.rectangle([0, h - 18, w, h], fill=(255, 110, 64))
    draw.rectangle([60, 80, w - 60, h - 80], outline=(70, 90, 130), width=3)

    font = ImageFont.load_default()
    draw.text((100, 130), "THON THON HUB", fill=(0, 220, 190), font=font)
    draw.text((100, 190), title_en, fill=(255, 255, 255), font=font)
    draw.text((100, 250), f"DATE: {date_str}", fill=(255, 200, 90), font=font)
    draw.text((100, 320), "OWNER: YAFA", fill=(200, 215, 240), font=font)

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


def build_all_five_contents(now_str: str):
    card_bytes = make_news_card(now_str, "MYANMAR TODAY NEWS")

    mm_news = ask_ai(
        f"ရက်စွဲနဲ့ အချိန်က {now_str} (မြန်မာစံတော်ချိန်) ဖြစ်တယ်။ "
        f"ဒီနေ့ မြန်မာသတင်း ခြုံငုံသုံးသပ်ချက်ကို ရက်စွဲနဲ့အတူ ရှင်းရှင်းလင်းလင်း ရေးပေးပါ။ "
        f"(Live news API မချိတ်ထားသေးကြောင်း အသိပေးပြီး ယေဘုယျ သုံးသပ်ချက်အနေနဲ့ ဖြေပါ။)"
    )

    world_news = ask_ai(
        f"ရက်စွဲနဲ့ အချိန်က {now_str} ဖြစ်တယ်။ "
        f"ကမ္ဘာ့သတင်း ခြုံငုံသုံးသပ်ချက် (နိုင်ငံတကာ၊ နည်းပညာ၊ စီးပွားရေး trend များ) ကို "
        f"မြန်မာလို ရှင်းရှင်းလင်းလင်း စီစဉ်ပေးပါ။ (Live news API မချိတ်ထားသေးကြောင်း အသိပေးပြီး ဖြေပါ။)"
    )

    tt_trend = ask_ai(
        f"ရက်စွဲ {now_str} အတွက် TikTok (TT) မှာ နာမည်ကြီးနေတဲ့ / လူကြိုက်များတဲ့ "
        f"video idea တွေ၊ hook တွေ၊ recap/edit style တွေနဲ့ caption တွေကို မြန်မာလို ရေးပေးပါ။"
    )

    game_news = ask_ai(
        f"ရက်စွဲ {now_str} အတွက် Gaming သတင်းများ၊ mobile/PC game trend တွေ၊ "
        f"esports နဲ့ tip တွေကို မြန်မာလို ရှင်းပြပေးပါ။"
    )

    football_info = ask_ai(
        f"လက်ရှိ ရက်စွဲနဲ့ အချိန်က {now_str} ဖြစ်တယ်။ "
        f"ဘောလုံးပွဲအတွက် (၁) ဘယ်အသင်းတွေ ဘယ်အချိန် ကစားမယ် (Schedule format) နဲ့ "
        f"(၂) ဒီနေ့ ဘယ်အချိန်မှာ ဘယ်အသင်း နိုင်သွားကြောင်း / ရလဒ် ကြည့်ရှုပုံ (Results & Winner format) "
        f"တို့ကို ရှင်းလင်းစွာ စီစဉ်ပေးပါ။ (Live sports API မချိတ်ထားသေးကြောင်း ပွင့်လင်းစွာ ပြောပြပါ။)"
    )

    return card_bytes, mm_news, world_news, tt_trend, game_news, football_info


def publish_all_to_channel(channel_target: str):
    now_str = get_mm_date()
    card_bytes, mm_news, world_news, tt_trend, game_news, football_info = build_all_five_contents(now_str)

    # 1. Myanmar News + Date + Photo Card
    bot.send_photo(
        channel_target,
        card_bytes,
        caption=f"📰 [1/5] ဒီနေ့ မြန်မာသတင်း\n📅 ရက်စွဲ: {now_str}\n{mm_news[:850]}",
    )
    # 2. World News
    bot.send_message(
        channel_target,
        f"🌍 [2/5] ကမ္ဘာ့သတင်း\n📅 ရက်စွဲ: {now_str}\n\n{world_news}",
    )
    # 3. TT Trending Video
    bot.send_message(
        channel_target,
        f"🎵 [3/5] TT Trending Video\n📅 ရက်စွဲ: {now_str}\n\n{tt_trend}",
    )
    # 4. Game News
    bot.send_message(
        channel_target,
        f"🎮 [4/5] Game သတင်းများ\n📅 ရက်စွဲ: {now_str}\n\n{game_news}",
    )
    # 5. Football Match & Result
    bot.send_message(
        channel_target,
        f"⚽ [5/5] ဘောလုံးပွဲ Schedule & ရလဒ်\n📅 ရက်စွဲ: {now_str}\n\n{football_info}",
    )


def main_menu_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("📰 မြန်မာသတင်း", callback_data="hub_mm_news"),
        InlineKeyboardButton("🌍 ကမ္ဘာ့သတင်း", callback_data="hub_world_news"),
        InlineKeyboardButton("🎵 TT Trending", callback_data="hub_tt_trend"),
        InlineKeyboardButton("🎮 Game သတင်း", callback_data="hub_game_news"),
        InlineKeyboardButton("⚽ ဘောလုံးပွဲ", callback_data="hub_football"),
    )
    return kb


@bot.message_handler(commands=["start", "help", "menu"])
def send_welcome(message):
    bot.send_message(
        message.chat.id,
        "မင်္ဂလာပါ ယဖ! ကျွန်မက Thon Thon ပါ။\n"
        "• Channel link (@channel သို့မဟုတ် t.me/channel) ပို့ပေးရင် ၅ ခုစလုံး Channel ထဲ ချက်ချင်းတင်ပေးပါ့မယ်။\n"
        "• အောက်က ခလုတ်တွေကို နှိပ်ပြီးလည်း ကြည့်လို့ရပါတယ်ရှင့်။\n"
        "• ပုံတစ်ပုံ ပို့ပြီး Edit နာမည် ရေးပို့ရင်လည်း ပုံထုတ်ပေးပါ့မယ်။",
        reply_markup=main_menu_keyboard(),
    )


@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    bot.answer_callback_query(call.id)
    now_str = get_mm_date()
    try:
        if call.data == "hub_mm_news":
            card_bytes = make_news_card(now_str, "MYANMAR TODAY NEWS")
            summary = ask_ai(f"ရက်စွဲ {now_str} အတွက် မြန်မာသတင်း ခြုံငုံသုံးသပ်ချက်ကို မြန်မာလို ရေးပေးပါ။")
            bot.send_photo(
                call.message.chat.id,
                card_bytes,
                caption=f"📅 ရက်စွဲ: {now_str}\n{summary[:900]}",
                reply_markup=main_menu_keyboard(),
            )
        elif call.data == "hub_world_news":
            reply = ask_ai(f"ရက်စွဲ {now_str} အတွက် ကမ္ဘာ့သတင်း ခြုံငုံသုံးသပ်ချက်ကို မြန်မာလို ရေးပေးပါ။")
            bot.send_message(call.message.chat.id, reply, reply_markup=main_menu_keyboard())
        elif call.data == "hub_tt_trend":
            reply = ask_ai(f"ရက်စွဲ {now_str} အတွက် TT trending video idea တွေကို မြန်မာလို ရေးပေးပါ။")
            bot.send_message(call.message.chat.id, reply, reply_markup=main_menu_keyboard())
        elif call.data == "hub_game_news":
            reply = ask_ai(f"ရက်စွဲ {now_str} အတွက် Game သတင်းများကို မြန်မာလို ရေးပေးပါ။")
            bot.send_message(call.message.chat.id, reply, reply_markup=main_menu_keyboard())
        elif call.data == "hub_football":
            reply = ask_ai(
                f"ရက်စွဲ {now_str} အတွက် ဘောလုံးပွဲ ကစားမယ့်အချိန်နဲ့ နိုင်သွားတဲ့အသင်း/ရလဒ် format ကို ရှင်းပြပေးပါ။"
            )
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

    channel_target = extract_channel_target(text)
    if channel_target:
        bot.reply_to(
            message,
            f"ပို့ပေးတဲ့ Channel ({channel_target}) ထဲမှာ မြန်မာသတင်း၊ ကမ္ဘာ့သတင်း၊ TT Trending၊ Game သတင်းနဲ့ ဘောလုံးပွဲ ၅ ခုစလုံးကို အခု တင်ပေးနေပါပြီ ယဖ...",
        )
        try:
            publish_all_to_channel(channel_target)
            bot.send_message(
                message.chat.id,
                f"✅ {channel_target} ထဲမှာ ၅ ခုစလုံး တင်ပြီးသွားပါပြီ ယဖ!",
                reply_markup=main_menu_keyboard(),
            )
        except Exception as e:
            bot.send_message(
                message.chat.id,
                f"Channel ထဲ တင်ရာမှာ Error တက်သွားပါတယ်: {e}\n"
                f"Bot ကို Channel ထဲ Admin ထည့်ပြီး Post Messages ဖွင့်ထားမထား စစ်ကြည့်ပါဦး ယဖ။",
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
