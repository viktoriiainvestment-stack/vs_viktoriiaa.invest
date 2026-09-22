import os
import requests

TELEGRAM_CRM_BOT_TOKEN = os.environ.get("TELEGRAM_CRM_BOT_TOKEN")
ADMIN_TELEGRAM_CHAT_ID = os.environ.get("ADMIN_TELEGRAM_CHAT_ID")
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN")
# RAILWAY_PUBLIC_DOMAIN — Railway сама підставляє цю змінну для сервісів
# із публічним доменом (без схеми, напр. "vsviktoriiaainvest-production.
# up.railway.app"). CRM_BASE_URL дає змогу задати адресу вручну, якщо
# колись з'явиться свій домен.
CRM_BASE_URL = os.environ.get("CRM_BASE_URL") or (
    f"https://{os.environ['RAILWAY_PUBLIC_DOMAIN']}" if os.environ.get("RAILWAY_PUBLIC_DOMAIN") else ""
)


def lead_url(lead_id):
    """Пряме посилання на картку ліда в СРМ — із токеном, щоб відкривалось
    одним тапом із Telegram без повторного логіну. Порожній рядок, якщо
    CRM_BASE_URL/RAILWAY_PUBLIC_DOMAIN не задано (посилання просто не
    додається до сповіщення)."""
    if not CRM_BASE_URL:
        return ""
    url = f"{CRM_BASE_URL}/?lead={lead_id}"
    if ADMIN_TOKEN:
        url += f"&token={ADMIN_TOKEN}"
    return url


def notify_admin(text):
    """Push a message to the admin's own Telegram chat.

    Uses the raw Bot API (not the telebot instance) so it works from any
    process — the Telegram bot, the lead webhook, or the daily digest —
    without them importing each other.
    """
    if not TELEGRAM_CRM_BOT_TOKEN or not ADMIN_TELEGRAM_CHAT_ID:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_CRM_BOT_TOKEN}/sendMessage",
            json={"chat_id": ADMIN_TELEGRAM_CHAT_ID, "text": text},
            timeout=10,
        )
    except requests.RequestException:
        pass
