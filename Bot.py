# telegram_shop.py
import logging
from flask import Flask, request, render_template_string, redirect, url_for
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler

# ----------------- AYARLAR -----------------
BOT_TOKEN = "8364968870:AAENjrhL1g1WUkJ4twmvJZIRf9gjthNWHzA"
ADMIN_TELEGRAM_ID = 7279061074  # Kendi Telegram ID'niz
# -------------------------------------------

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --------------- VERİ DEPOLAMA ----------------
# Basit dictionary ile veri saklıyoruz. İster SQLite da kullanabilirsin.
categories = {"Elektronik": ["Telefon", "Laptop"], "Giyim": ["Tişört", "Pantolon"]}
user_balances = {}  # {username: bakiye}
pending_orders = []  # {user, product, category}
# ------------------------------------------------

# ------------------ TELEGRAM BOT -----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("Mağazayı Aç", web_app=url)]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Mini mağazayı açmak için tıklayın:", reply_markup=reply_markup)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

def run_telegram_bot():
    global url
    url = "http://45.12.254.167:5000/webapp"  # VPS IP veya domain
    app_bot = Application.builder().token(BOT_TOKEN).build()
    app_bot.add_handler(CommandHandler("start", start))
    app_bot.add_handler(CallbackQueryHandler(button_handler))
    logging.info("Bot çalışıyor...")
    app_bot.run_polling()

# ------------------ FLASK WEBAPP -----------------
flask_app = Flask(__name__)

WEBAPP_HTML = """
<!DOCTYPE html>
<html>
<head><title>Mini Mağaza</title></head>
<body>
<h1>Mağazaya Hoşgeldiniz!</h1>
<h2>Kategoriler:</h2>
<ul>
{% for category in categories %}
  <li><a href="/webapp/{{ category }}">{{ category }}</a></li>
{% endfor %}
</ul>
</body>
</html>
"""

CATEGORY_HTML = """
<!DOCTYPE html>
<html>
<head><title>{{ category }} Ürünleri</title></head>
<body>
<h1>{{ category }} Ürünleri</h1>
<ul>
{% for product in products %}
  <li>{{ product }} - <a href="/webapp/buy/{{ category }}/{{ product }}">Satın Al</a></li>
{% endfor %}
</ul>
<a href="/webapp">Geri</a>
</body>
</html>
"""

@app.route("/webapp")
def webapp_index():
    return render_template_string(WEBAPP_HTML, categories=categories.keys())

@app.route("/webapp/<category>")
def webapp_category(category):
    products = categories.get(category, [])
    return render_template_string(CATEGORY_HTML, category=category, products=products)

@app.route("/webapp/buy/<category>/<product>")
def webapp_buy(category, product):
    # Basit: kullanıcı info yok, örnek username placeholder
    username = "testuser"
    pending_orders.append({"user": username, "category": category, "product": product})
    # Telegram'a bildirim gönder
    import requests
    requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage?chat_id={ADMIN_TELEGRAM_ID}&text={username} kullanıcısı {product} ürününü satın aldı!")
    return f"✅ {product} ürünü satın alındı. Admin bilgilendirildi."

# ------------------ RUN BOTH -----------------
if __name__ == "__main__":
    # Telegram botu ayrı threadde çalışsın
    t = Thread(target=run_telegram_bot)
    t.start()
    
    # Flask webapp
    flask_app.run(host="0.0.0.0", port=5000)
