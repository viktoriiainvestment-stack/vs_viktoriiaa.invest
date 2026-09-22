import os
import re
import time
import traceback

import telebot
from telebot import types

from db import find_by_channel, create_lead, update_lead
from notifications import notify_admin, lead_url


def _notify_new_lead(prefix, lead, extra=""):
    msg = f"{prefix}{extra}"
    url = lead_url(lead["id"])
    if url:
        msg += f"\n{url}"
    notify_admin(msg)

TOKEN = os.environ.get("TELEGRAM_CRM_BOT_TOKEN")
bot = telebot.TeleBot(TOKEN) if TOKEN else None

PHONE_RE = re.compile(r"(\+?\d[\d\s\-\(\)]{7,}\d)")

WELCOME = (
    "Вітаємо! Дякуємо за звернення щодо інвестиційної нерухомості 🏡\n"
    "Поділіться, будь ласка, номером телефону кнопкою нижче — і Вікторія "
    "зв'яжеться з вами. Або просто напишіть, що саме цікавить."
)
ACK = "Дякуємо, заявку отримано! Вікторія зв'яжеться найближчим часом."


def _contact_keyboard():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    kb.add(types.KeyboardButton("📱 Поділитись контактом", request_contact=True))
    return kb


def send_message(chat_id, text):
    """Used both for admin-picked scripts and for proactive outbound texts."""
    if bot:
        bot.send_message(chat_id, text)


if bot:

    @bot.message_handler(commands=["start"])
    def handle_start(message):
        chat_id = str(message.chat.id)
        lead = find_by_channel("telegram", chat_id)
        if not lead:
            new_lead = create_lead({
                "name": message.from_user.full_name or "",
                "stage": "cold",
                "channel": "telegram",
                "externalId": chat_id,
                "notes": "Розпочав діалог у Telegram",
            })
            _notify_new_lead("🆕 Новий лід (Telegram): ", new_lead, message.from_user.full_name or chat_id)
        bot.send_message(chat_id, WELCOME, reply_markup=_contact_keyboard())

    @bot.message_handler(commands=["id"])
    def handle_id(message):
        # Lets the admin grab their own chat_id once, to put in ADMIN_TELEGRAM_CHAT_ID.
        bot.send_message(message.chat.id, f"Ваш chat_id: {message.chat.id}")

    @bot.message_handler(content_types=["contact"])
    def handle_contact(message):
        chat_id = str(message.chat.id)
        phone = message.contact.phone_number
        name = f"{message.contact.first_name or ''} {message.contact.last_name or ''}".strip()
        lead = find_by_channel("telegram", chat_id)
        if lead:
            update_lead(lead["id"], {"phone": phone, "name": name or lead.get("name", "")})
        else:
            new_lead = create_lead({
                "name": name, "phone": phone, "stage": "cold",
                "channel": "telegram", "externalId": chat_id,
            })
            _notify_new_lead("🆕 Новий лід (Telegram): ", new_lead, f"{name}, {phone}")
        bot.send_message(chat_id, ACK, reply_markup=types.ReplyKeyboardRemove())

    @bot.message_handler(func=lambda m: True, content_types=["text"])
    def handle_text(message):
        chat_id = str(message.chat.id)
        text = message.text
        phone_match = PHONE_RE.search(text)
        lead = find_by_channel("telegram", chat_id)
        if not lead:
            new_lead = create_lead({
                "name": message.from_user.full_name or "",
                "phone": phone_match.group(1) if phone_match else "",
                "stage": "cold", "channel": "telegram", "externalId": chat_id,
                "notes": text,
            })
            _notify_new_lead("🆕 Новий лід (Telegram): ", new_lead, f"{message.from_user.full_name or chat_id}\n{text}")
        else:
            updates = {"notes": ((lead.get("notes") or "") + "\n" + text).strip()}
            if phone_match and not lead.get("phone"):
                updates["phone"] = phone_match.group(1)
            update_lead(lead["id"], updates)
        bot.send_message(chat_id, ACK)


def start_polling():
    if not bot:
        print("TELEGRAM_CRM_BOT_TOKEN не задано — CRM-бот Telegram вимкнено.", flush=True)
        return
    print(f"CRM-бот стартує (токен закінчується на ...{TOKEN[-4:]})", flush=True)
    while True:
        try:
            bot.infinity_polling(skip_pending=True)
        except Exception:
            print("CRM-бот впав з помилкою:", flush=True)
            traceback.print_exc()
            time.sleep(5)
