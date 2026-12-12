import logging
import os
import threading
from flask import Flask
import telebot
from groq import Groq

logging.getLogger("werkzeug").disabled = True

BOT_TOKEN = "9151692862:AAE99HgZPaqHPd2DCVejvQ1kuSMgjKqjrsE"
GROQ_API_KEY = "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"

bot = telebot.TeleBot(BOT_TOKEN)
groq_client = Groq(api_key=GROQ_API_KEY)

app = Flask(__name__)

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
        m.id for m in models_resp.data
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

@bot.message_handler(commands=["start", "help"])
def send_welcome(message):
    bot.reply_to(message, "မင်္ဂလာပါ! ကျွန်မက Thon Thon ပါ။ စကားပြောကြမယ်ရှင့်။")

@bot.message_handler(func=lambda message: True)
def handle_message(message):
    try:
        model_name = get_available_model()
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": message.text},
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
