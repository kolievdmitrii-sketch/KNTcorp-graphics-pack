#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import subprocess
import sys
import logging
import sqlite3
import time
from telegram import Update, LabeledPrice, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import Application, CommandHandler, PreCheckoutQueryHandler, MessageHandler, filters, CallbackContext, CallbackQueryHandler
from telegram.error import TimedOut, NetworkError, RetryAfter

# ================= АВТОУСТАНОВКА =================
def install_package(package):
    subprocess.check_call([sys.executable, "-m", "pip", "install", package])

def check_and_install_dependencies():
    required_packages = ["python-telegram-bot==20.7"]
    for package in required_packages:
        try:
            __import__(package.split("==")[0].replace("-", "_"))
            print(f"✅ {package} уже установлен")
        except ImportError:
            print(f"📦 Устанавливаю {package}...")
            install_package(package)
            print(f"✅ {package} установлен!")

print("=" * 50)
print("🔍 ПРОВЕРКА ЗАВИСИМОСТЕЙ...")
print("=" * 50)
check_and_install_dependencies()
print("=" * 50)
print("🚀 ЗАПУСК БОТА...")
print("=" * 50)

# ================= ОСНОВНОЙ КОД =================
# ТОКЕН БЕРЁТСЯ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ (НАСТРАИВАЕТСЯ В KUBERNS)
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

if not BOT_TOKEN:
    print("❌ ОШИБКА: Не найден TELEGRAM_BOT_TOKEN в переменных окружения!")
    print("📌 Добавь переменную окружения TELEGRAM_BOT_TOKEN в настройках Kuberns")
    sys.exit(1)

# ССЫЛКА ПОСЛЕ ОПЛАТЫ
VHS_LINK = "https://drive.google.com/file/d/1mso4618QD_QS6L0cNbvznJqh0sZeYlwv/view?usp=sharing"

# ЦЕНА 2000 ЗВЕЗД
VHS_PRICE = 2000
PRODUCT_VHS = "vhs_pack_001"

user_language = {}

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", 
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ================= ТЕКСТЫ =================
TEXTS = {
    "en": {
        "menu": "🎬 MAIN MENU\n\nChoose a pack to buy:",
        "vhs_pack": "📀 VHS PACK\n⭐️ Price: 2000 stars\n\n👇 Click BUY to get access:",
        "realistic_pack": "🎥 REALISTIC PACK\n⭐️ Price: 5 stars\n\n⏳ COMING SOON!\n\nWe are working on it! 🚀",
        "already_bought": "✅ You already have VHS PACK!\n\n📁 Download link:\n{link}",
        "buy_btn": "⭐️ BUY VHS PACK (2000 stars)",
        "get_link_btn": "📁 Get download link",
        "help_btn": "❓ Help",
        "back_btn": "🔙 Back to menu",
        "help_text": "📖 HELP\n\n📀 VHS PACK - 2000 stars (AVAILABLE)\n🎥 REALISTIC PACK - COMING SOON\n\nCommands:\n/start - Main menu\n/language - Change language",
        "no_access": "❌ You haven't bought VHS PACK yet!\n\n⭐️ Price: 2000 stars\n👇 Click BUY below:",
        "payment_success": "✅ PAYMENT SUCCESSFUL!\n\nYou now have access to VHS PACK!",
        "link_text": "📁 YOUR DOWNLOAD LINK:\n\n{link}",
        "lang_selected": "🌐 Language changed to English",
        "select_lang": "🌐 Choose language:",
    },
    "ru": {
        "menu": "🎬 ГЛАВНОЕ МЕНЮ\n\nВыбери пак для покупки:",
        "vhs_pack": "📀 VHS PACK\n⭐️ Цена: 2000 звезд\n\n👇 Нажми КУПИТЬ чтобы получить доступ:",
        "realistic_pack": "🎥 REALISTIC PACK\n⭐️ Цена: 5 звезд\n\n⏳ СКОРО!\n\nМы работаем над ним! 🚀",
        "already_bought": "✅ У тебя уже есть VHS PACK!\n\n📁 Ссылка для скачивания:\n{link}",
        "buy_btn": "⭐️ КУПИТЬ VHS PACK (2000 звезд)",
        "get_link_btn": "📁 Получить ссылку",
        "help_btn": "❓ Помощь",
        "back_btn": "🔙 Назад в меню",
        "help_text": "📖 ПОМОЩЬ\n\n📀 VHS PACK - 2000 звезд (ДОСТУПЕН)\n🎥 REALISTIC PACK - СКОРО\n\nКоманды:\n/start - Главное меню\n/language - Сменить язык",
        "no_access": "❌ Ты ещё не купил VHS PACK!\n\n⭐️ Цена: 2000 звезд\n👇 Нажми КУПИТЬ:",
        "payment_success": "✅ ОПЛАТА ПРОШЛА!\n\nТеперь у тебя есть доступ к VHS PACK!",
        "link_text": "📁 ТВОЯ ССЫЛКА ДЛЯ СКАЧИВАНИЯ:\n\n{link}",
        "lang_selected": "🌐 Язык изменён на Русский",
        "select_lang": "🌐 Выбери язык:",
    }
}

def get_text(user_id, key, **kwargs):
    lang = user_language.get(user_id, "en")
    text = TEXTS[lang].get(key, TEXTS["en"][key])
    return text.format(**kwargs) if kwargs else text

# ================= БАЗА ДАННЫХ =================
def init_database():
    conn = sqlite3.connect("payments.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS paid_users (user_id INTEGER PRIMARY KEY)''')
    c.execute('''CREATE TABLE IF NOT EXISTS user_lang (user_id INTEGER PRIMARY KEY, lang TEXT)''')
    conn.commit()
    conn.close()

def is_user_paid(user_id):
    conn = sqlite3.connect("payments.db")
    c = conn.cursor()
    c.execute("SELECT 1 FROM paid_users WHERE user_id = ?", (user_id,))
    result = c.fetchone() is not None
    conn.close()
    return result

def mark_user_paid(user_id):
    conn = sqlite3.connect("payments.db")
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO paid_users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

def load_user_language():
    global user_language
    conn = sqlite3.connect("payments.db")
    c = conn.cursor()
    c.execute("SELECT user_id, lang FROM user_lang")
    for user_id, lang in c.fetchall():
        user_language[user_id] = lang
    conn.close()

def save_user_language(user_id, lang):
    conn = sqlite3.connect("payments.db")
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO user_lang (user_id, lang) VALUES (?, ?)", (user_id, lang))
    conn.commit()
    conn.close()
    user_language[user_id] = lang

# ================= КЛАВИАТУРЫ =================
def get_main_menu_keyboard(user_id):
    keyboard = [
        [InlineKeyboardButton("📀 VHS PACK (2000⭐)", callback_data="show_vhs")],
        [InlineKeyboardButton("🎥 REALISTIC PACK (5⭐)", callback_data="show_realistic")],
        [InlineKeyboardButton("❓ " + get_text(user_id, "help_btn"), callback_data="help")],
        [InlineKeyboardButton("🌐 " + get_text(user_id, "select_lang"), callback_data="language")],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_back_keyboard(user_id):
    keyboard = [[InlineKeyboardButton(get_text(user_id, "back_btn"), callback_data="menu")]]
    return InlineKeyboardMarkup(keyboard)

# ================= ФУНКЦИИ БОТА =================
async def post_init(app):
    commands = [
        BotCommand("start", "Main menu"),
        BotCommand("language", "Change language"),
        BotCommand("help", "Help"),
    ]
    await app.bot.set_my_commands(commands)

async def start(update, context):
    await show_menu(update, context)

async def show_menu(update, context):
    user_id = update.effective_user.id
    
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            get_text(user_id, "menu"),
            reply_markup=get_main_menu_keyboard(user_id)
        )
    else:
        await update.message.reply_text(
            get_text(user_id, "menu"),
            reply_markup=get_main_menu_keyboard(user_id)
        )

# ================= VHS PACK =================
async def show_vhs(update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if is_user_paid(user_id):
        keyboard = [
            [InlineKeyboardButton(get_text(user_id, "get_link_btn"), callback_data="get_link")],
            [InlineKeyboardButton(get_text(user_id, "back_btn"), callback_data="menu")],
        ]
        await query.edit_message_text(
            get_text(user_id, "already_bought", link=VHS_LINK),
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    keyboard = [
        [InlineKeyboardButton(get_text(user_id, "buy_btn"), callback_data="buy_vhs")],
        [InlineKeyboardButton(get_text(user_id, "back_btn"), callback_data="menu")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        get_text(user_id, "vhs_pack"),
        reply_markup=reply_markup
    )

async def buy_vhs(update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if is_user_paid(user_id):
        await query.edit_message_text(
            get_text(user_id, "already_bought", link=VHS_LINK),
            reply_markup=get_back_keyboard(user_id)
        )
        return
    
    try:
        await context.bot.send_invoice(
            chat_id=query.message.chat_id,
            title="📀 VHS PACK",
            description="Buy VHS pack for 2000 stars",
            payload=PRODUCT_VHS,
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice(label="Stars", amount=VHS_PRICE)],
            start_parameter="buy_vhs",
        )
    except Exception as e:
        logger.error(f"Error: {e}")
        await query.edit_message_text("❌ Error creating payment")

async def get_link(update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if is_user_paid(user_id):
        await query.edit_message_text(
            get_text(user_id, "link_text", link=VHS_LINK),
            reply_markup=get_back_keyboard(user_id)
        )
    else:
        keyboard = [
            [InlineKeyboardButton(get_text(user_id, "buy_btn"), callback_data="buy_vhs")],
            [InlineKeyboardButton(get_text(user_id, "back_btn"), callback_data="menu")],
        ]
        await query.edit_message_text(
            get_text(user_id, "no_access"),
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

# ================= REALISTIC PACK (СКОРО) =================
async def show_realistic(update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    keyboard = [
        [InlineKeyboardButton(get_text(user_id, "back_btn"), callback_data="menu")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        get_text(user_id, "realistic_pack"),
        reply_markup=reply_markup
    )

# ================= ОБЩИЕ ФУНКЦИИ =================
async def show_help(update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    await query.edit_message_text(
        get_text(user_id, "help_text"),
        reply_markup=get_back_keyboard(user_id)
    )

async def language_menu(update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    keyboard = [
        [InlineKeyboardButton("🇷🇺 Русский", callback_data="lang_ru")],
        [InlineKeyboardButton("🇬🇧 English", callback_data="lang_en")],
        [InlineKeyboardButton(get_text(user_id, "back_btn"), callback_data="menu")],
    ]
    await query.edit_message_text(
        get_text(user_id, "select_lang"),
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def set_language(update, context, lang):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    save_user_language(user_id, lang)
    
    await query.edit_message_text(
        get_text(user_id, "lang_selected"),
        reply_markup=get_back_keyboard(user_id)
    )

async def pre_checkout_callback(update, context):
    query = update.pre_checkout_query
    await query.answer(ok=True)

async def successful_payment_callback(update, context):
    user_id = update.effective_user.id
    mark_user_paid(user_id)
    
    keyboard = [[InlineKeyboardButton("📁 Get download link", callback_data="get_link")]]
    await update.message.reply_text(
        get_text(user_id, "payment_success"),
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def language_command(update, context):
    user_id = update.effective_user.id
    keyboard = [
        [InlineKeyboardButton("🇷🇺 Русский", callback_data="lang_ru")],
        [InlineKeyboardButton("🇬🇧 English", callback_data="lang_en")],
    ]
    await update.message.reply_text(
        get_text(user_id, "select_lang"),
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def help_command(update, context):
    user_id = update.effective_user.id
    await update.message.reply_text(
        get_text(user_id, "help_text")
    )

async def button_callback(update, context):
    query = update.callback_query
    data = query.data
    
    if data == "menu":
        await show_menu(update, context)
    elif data == "show_vhs":
        await show_vhs(update, context)
    elif data == "show_realistic":
        await show_realistic(update, context)
    elif data == "buy_vhs":
        await buy_vhs(update, context)
    elif data == "get_link":
        await get_link(update, context)
    elif data == "help":
        await show_help(update, context)
    elif data == "language":
        await language_menu(update, context)
    elif data == "lang_ru":
        await set_language(update, context, "ru")
    elif data == "lang_en":
        await set_language(update, context, "en")

# ================= ОБРАБОТЧИК ОШИБОК =================
async def error_handler(update: Update, context: CallbackContext):
    error = context.error
    logger.error(f"Ошибка: {type(error).__name__} - {error}")

# ================= ЗАПУСК =================
def main():
    init_database()
    load_user_language()
    
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("language", language_command))
    app.add_handler(CommandHandler("help", help_command))
    
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(PreCheckoutQueryHandler(pre_checkout_callback))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))
    app.add_error_handler(error_handler)
    
    print("\n" + "=" * 50)
    print("✅ БОТ ЗАПУЩЕН!")
    print("📀 VHS PACK - 2000 звезд (ДОСТУПЕН)")
    print("🎥 REALISTIC PACK - СКОРО")
    print("📁 Ссылка после оплаты: " + VHS_LINK)
    print("=" * 50)
    print("📱 Открой Telegram и напиши /start")
    print("=" * 50 + "\n")
    
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()