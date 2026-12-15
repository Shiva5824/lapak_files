import sqlite3
import random
import string
import requests
import time

# ==========================================
# CONFIGURATION
# ==========================================
BOT_TOKEN = "9045564777:AAERa5-ijQbvlEU7cuZDCdkkPiH43tBcUN8"
ADMIN_CHAT_ID = "6144082069"
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

def init_db():
    conn = sqlite3.connect("licenses.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS codes (
                    code TEXT PRIMARY KEY,
                    is_active INTEGER DEFAULT 1,
                    device_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )''')
    conn.commit()
    conn.close()

def send_message(chat_id, text):
    try:
        requests.post(f"{API_URL}/sendMessage", json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=5)
    except Exception as e:
        print("Telegram send error:", e)

def handle_command(chat_id, command, args):
    # Admin security check
    if str(chat_id) != ADMIN_CHAT_ID:
        send_message(chat_id, "⛔ <b>Unauthorized.</b> Only the admin can use this bot.")
        return

    conn = sqlite3.connect("licenses.db")
    c = conn.cursor()

    if command in ["/start", "/help"]:
        msg = (
            "<b>🔑 Lapak 10-Digit Activation Bot:</b>\n\n"
            "• <code>/generate</code> - Generate a new 10-digit activation code\n"
            "• <code>/revoke CODE</code> - Revoke an existing code (e.g. <code>/revoke 1234567890</code>)\n"
            "• <code>/list</code> - View recent codes & registered devices"
        )
        send_message(chat_id, msg)

    elif command == "/generate":
        code = ''.join(random.choices(string.digits, k=10))
        c.execute("INSERT INTO codes (code, is_active) VALUES (?, 1)", (code,))
        conn.commit()
        send_message(chat_id, f"<b>✅ New 10-Digit Code Generated:</b>\n<code>{code}</code>\n\n<i>Give this code to your customer.</i>")

    elif command == "/revoke":
        if not args:
            send_message(chat_id, "⚠️ Usage: <code>/revoke 1234567890</code>")
        else:
            target_code = args[0]
            c.execute("UPDATE codes SET is_active = 0 WHERE code = ?", (target_code,))
            conn.commit()
            send_message(chat_id, f"<b>🚫 Code Revoked:</b> <code>{target_code}</code>")

    elif command == "/list":
        c.execute("SELECT code, is_active, device_id FROM codes ORDER BY created_at DESC LIMIT 20")
        rows = c.fetchall()
        if not rows:
            send_message(chat_id, "No activation codes found.")
        else:
            lines = ["<b>📋 Recent Activation Codes:</b>\n"]
            for r_code, r_active, r_device in rows:
                status = "✅ Active" if r_active == 1 else "🚫 Revoked"
                dev = r_device if r_device else "Unbound"
                lines.append(f"• <code>{r_code}</code> | {status} | Device: <code>{dev}</code>")
            send_message(chat_id, "\n".join(lines))

    conn.close()

def poll_updates():
    init_db()
    offset = 0
    print(f"Telegram Bot Started for Admin ID: {ADMIN_CHAT_ID}...")
    send_message(ADMIN_CHAT_ID, "🚀 <b>Lapak License Bot is Online!</b>\nType <code>/generate</code> to create a code.")

    while True:
        try:
            res = requests.get(f"{API_URL}/getUpdates", params={"offset": offset, "timeout": 30}, timeout=35).json()
            if res.get("ok"):
                for update in res.get("result", []):
                    offset = update["update_id"] + 1
                    msg = update.get("message", {})
                    text = msg.get("text", "").strip()
                    chat_id = msg.get("chat", {}).get("id")

                    if text.startswith("/"):
                        parts = text.split()
                        cmd = parts[0].lower()
                        args = parts[1:]
                        handle_command(chat_id, cmd, args)
        except Exception as e:
            print("Polling error:", e)
            time.sleep(3)

if __name__ == "__main__":
    poll_updates()
