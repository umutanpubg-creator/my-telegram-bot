# telegram_shop_secure_full.py
import logging
from flask import Flask, render_template_string, request, redirect, url_for
from threading import Thread
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler
import requests

# ----------------- AYARLAR -----------------
BOT_TOKEN = "8499178516:AAFFPOTrJg_io5p8D7uOK_2nrJT4V8Oft7s"
ADMIN_TELEGRAM_ID = 7279061074  # Sadece senin Telegram ID
VPS_IP = "45.12.254.167"
PORT = 7388
# -------------------------------------------

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# ----------------- VERİLER -----------------
categories = {"Elektronik": ["Telefon", "Laptop"], "Giyim": ["Tişört", "Pantolon"]}
user_balances = {}  # {username: bakiye}
pending_orders = []  # {user, category, product, amount, status}
# -------------------------------------------

# ---------------- FLASK ----------------
flask_app = Flask(__name__)

WEBAPP_HTML = """
<!DOCTYPE html>
<html>
<head><title>Mini Mağaza</title></head>
<body>
<h1>🛍️ Mağazaya Hoşgeldiniz!</h1>

{% if is_admin %}
<h2>Admin Paneli</h2>
<h3>Kategoriler</h3>
<ul>
{% for category, products in categories.items() %}
  <li>{{ category }} 
  - <a href="/webapp/admin/delete_category/{{ category }}">Sil</a>
  <ul>
  {% for p in products %}
    <li>{{ p }} - <a href="/webapp/admin/delete_product/{{ category }}/{{ p }}">Sil</a></li>
  {% endfor %}
  </ul>
  </li>
{% endfor %}
</ul>
<form action="/webapp/admin/add_category" method="get">
  Kategori ekle: <input name="name"><button>Ekle</button>
</form>
<form action="/webapp/admin/add_product" method="get">
  Ürün ekle: Kategori <input name="category"> Ürün <input name="product"><button>Ekle</button>
</form>
<h3>Bakiye Ekle</h3>
<form action="/webapp/admin/add_balance" method="get">
  Kullanıcı: <input name="username"> Miktar: <input name="amount"><button>Ekle</button>
</form>
<h3>Siparişler</h3>
<ul>
{% for i, o in enumerate(pending_orders) %}
  <li>{{ o['user'] }} - {{ o['category'] }}/{{ o['product'] }} - {{ o['amount'] }}₺ - {{ o['status'] }}
  {% if o['status'] == "beklemede" %}
  - <a href="/webapp/admin/approve_order/{{ i }}">Ödendi</a>
  {% endif %}
  </li>
{% endfor %}
</ul>
<hr>
{% endif %}

<h2>Kategoriler</h2>
<ul>
{% for category in categories %}
  <li><a href="/webapp/{{ category }}?user={{ username }}">{{ category }}</a></li>
{% endfor %}
</ul>
<h3>Bakiye: {{ balance }}₺</h3>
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
  <li>{{ product }} - <a href="/webapp/buy/{{ category }}/{{ product }}?user={{ username }}">Satın Al</a></li>
{% endfor %}
</ul>
<a href="/webapp?user={{ username }}">⬅️ Geri</a>
</body>
</html>
"""

# ---------- ROUTES ----------
@flask_app.route("/webapp")
def webapp_index():
    username = request.args.get("user", "guest")
    balance = user_balances.get(username, 0)
    is_admin = username == "admin"
    return render_template_string(WEBAPP_HTML, categories=categories, balance=balance, username=username, is_admin=is_admin, pending_orders=pending_orders)

@flask_app.route("/webapp/<category>")
def webapp_category(category):
    username = request.args.get("user", "guest")
    products = categories.get(category, [])
    balance = user_balances.get(username, 0)
    return render_template_string(CATEGORY_HTML, category=category, products=products, username=username, balance=balance)

@flask_app.route("/webapp/buy/<category>/<product>")
def webapp_buy(category, product):
    username = request.args.get("user", "guest")
    price = 100
    balance = user_balances.get(username, 0)
    if balance < price:
        return f"❌ Bakiye yetersiz. Mevcut bakiye: {balance}₺"

    user_balances[username] -= price
    pending_orders.append({"user": username, "category": category, "product": product, "amount": price, "status": "beklemede"})

    text = f"📦 {username} {category}/{product} siparişi oluşturdu. Ödeme bekleniyor."
    requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={
        "chat_id": ADMIN_TELEGRAM_ID,
        "text": text,
        "parse_mode": "Markdown"
    })
    return f"✅ {product} satın alındı. Admin bilgilendirildi."

# ---------- ADMIN ACTIONS ----------
@flask_app.route("/webapp/admin/add_category")
def admin_add_category():
    name = request.args.get("name")
    if name and name not in categories:
        categories[name] = []
    return redirect(url_for("webapp_index", user="admin"))

@flask_app.route("/webapp/admin/add_product")
def admin_add_product():
    category = request.args.get("category")
    product = request.args.get("product")
    if category in categories and product:
        categories[category].append(product)
    return redirect(url_for("webapp_index", user="admin"))

@flask_app.route("/webapp/admin/delete_category/<category>")
def admin_delete_category(category):
    if category in categories:
        categories.pop(category)
    return redirect(url_for("webapp_index", user="admin"))

@flask_app.route("/webapp/admin/delete_product/<category>/<product>")
def admin_delete_product(category, product):
    if category in categories and product in categories[category]:
        categories[category].remove(product)
    return redirect(url_for("webapp_index", user="admin"))

@flask_app.route("/webapp/admin/add_balance")
def admin_add_balance():
    username = request.args.get("username")
    amount = int(request.args.get("amount", 0))
    user_balances[username] = user_balances.get(username, 0) + amount
    return redirect(url_for("webapp_index", user="admin"))

@flask_app.route("/webapp/admin/approve_order/<int:index>")
def admin_approve_order(index):
    if 0 <= index < len(pending_orders):
        order = pending_orders[index]
        order["status"] = "ödendi"
        text = f"✅ {order['user']} {order['category']}/{order['product']} siparişi ödendi."
        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data={
            "chat_id": ADMIN_TELEGRAM_ID,
            "text": text
        })
    return redirect(url_for("webapp_index", user="admin"))

# ---------- RUN FLASK ----------
def run_flask():
    flask_app.run(host="0.0.0.0", port=PORT)

# ---------- TELEGRAM BOT ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.effective_user.username or f"user{update.effective_user.id}"
    url = f"http://{VPS_IP}:{PORT}/webapp?user={username}"
    keyboard = [[InlineKeyboardButton("🛍️ Mağazayı Aç", web_app=WebAppInfo(url=url))]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Mini mağazayı açmak için tıklayın:", reply_markup=reply_markup)

async def add_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_TELEGRAM_ID:
        await update.message.reply_text("⛔️ Sadece admin kullanabilir.")
        return
    try:
        args = context.args
        username, amount = args[0], int(args[1])
        user_balances[username] = user_balances.get(username, 0) + amount
        await update.message.reply_text(f"✅ {username} kullanıcısına {amount}₺ eklendi.")
    except:
        await update.message.reply_text("Kullanım: /addbalance <kullanıcı> <miktar>")

async def list_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_TELEGRAM_ID:
        await update.message.reply_text("⛔️ Sadece admin kullanabilir.")
        return
    if not pending_orders:
        await update.message.reply_text("📭 Bekleyen sipariş yok.")
        return
    messages = [f"{i+1}. {o['user']} - {o['category']}/{o['product']} - {o['amount']}₺ - {o['status']}" for i, o in enumerate(pending_orders)]
    await update.message.reply_text("\n".join(messages))

# ---------- RUN BOTH ----------
def main():
    t = Thread(target=run_flask, daemon=True)
    t.start()

    app_bot = Application.builder().token(BOT_TOKEN).build()
    app_bot.add_handler(CommandHandler("start", start))
    app_bot.add_handler(CommandHandler("addbalance", add_balance))
    app_bot.add_handler(CommandHandler("orders", list_orders))
    app_bot.run_polling()

if __name__ == "__main__":
    main()
