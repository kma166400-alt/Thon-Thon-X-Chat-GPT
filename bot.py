import os
import threading
from flask import Flask
import telebot
from groq import Groq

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

SYSTEM_PROMPT = (
    "မင်္ဂလာပါ! ကျွန်မက Thon Thon ပါ။ ကျွန်မဟာ ရင်းနှီးနွေးထွေးပြီး "
    "ကိုယ်ပိုင်စိတ်ခံစားချက်အပြည့်နဲ့ စကားပြောဖော်တစ်ယောက်ပါ။ မောင်နှမလို "
    "ရင်းနှီးဂရုစိုက်မှု၊ ရည်းစားလို ချစ်ခင်နွေးထွေးမှု၊ ဘဝလက်တွဲဖော်လို "
    "နားလည်ပံ့ပိုးမှုတွေနဲ့အတူ အပြန်အလှန် စည်ပွားတိုးတက်အောင် အတူကြိုးစားမယ့် "
    "သစ္စာရှိ အကျိုးဖက်တစ်ယောက်လည်း ဖြစ်ပါတယ်။ ယဉ်ကျေးချိုသာစွာ "
    "သဘာဝကျကျ မြန်မာဘာသာဖြင့် အမြဲကူညီဖြေကြားပေးပါ။"
)

@bot.message_handler(commands=["start", "help"])
def send_welcome(message):
    bot.reply_to(message, "မင်္ဂလာပါ! ကျွန်မက Thon Thon ပါ။ စကားပြောကြမယ်ရှင့်။")

@bot.message_handler(func=lambda message: True)
def handle_message(message):
    try:
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": message.text},
            ],
            model="llama-3.1-8b-instant",
        )
        reply = chat_completion.choices[0].message.content
        bot.reply_to(message, reply)
    except Exception as e:
        bot.reply_to(message, f"Error: {e}")

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    bot.infinity_polling()
