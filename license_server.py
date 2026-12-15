import random
import string
import sqlite3
import requests
from flask import Flask, request, jsonify

# ==========================================
# CONFIGURATION
# ==========================================
TELEGRAM_BOT_TOKEN = "9045564777:AAERa5-ijQbvlEU7cuZDCdkkPiH43tBcUN8"
TELEGRAM_CHAT_ID = "6144082069"

app = Flask(__name__)

# --- Database Setup ---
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

init_db()

def send_telegram_msg(message):
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN":
        print(f"[Telegram Notification]: {message}")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, json=payload, timeout=5)
    except Exception as e:
        print(f"Telegram notification error: {e}")

# --- API Endpoints ---

@app.route("/", methods=["GET"])
@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "online", "service": "Lapak License Verification Server"})

@app.route("/generate_code", methods=["GET", "POST"])
def generate_code_api():
    """Generates a random 10-digit activation code"""
    code = ''.join(random.choices(string.digits, k=10))
    conn = sqlite3.connect("licenses.db")
    c = conn.cursor()
    c.execute("INSERT INTO codes (code, is_active) VALUES (?, 1)", (code,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "code": code})

@app.route("/verify", methods=["GET", "POST"])
def verify_code():
    """Verifies a 10-digit code and binds it to device_id"""
    if request.method == "POST":
        data = request.json or {}
        code = data.get("code")
        device_id = data.get("device_id", "UNKNOWN_DEVICE")
    else:
        code = request.args.get("code")
        device_id = request.args.get("device_id", "UNKNOWN_DEVICE")

    if not code or len(code) != 10 or not code.isdigit():
        return jsonify({"valid": False, "message": "Invalid 10-digit code format."}), 400

    conn = sqlite3.connect("licenses.db")
    c = conn.cursor()
    c.execute("SELECT is_active, device_id FROM codes WHERE code = ?", (code,))
    row = c.fetchone()

    if not row:
        conn.close()
        return jsonify({"valid": False, "message": "Code not found."}), 404

    is_active, registered_device = row

    if is_active == 0:
        conn.close()
        return jsonify({"valid": False, "message": "Code has been revoked/used."}), 403

    # Bind code to device_id if not already bound
    if registered_device is None:
        c.execute("UPDATE codes SET device_id = ? WHERE code = ?", (device_id, code))
        conn.commit()
        # Send Telegram notification to admin
        msg = f"<b>🎉 New Device Activated!</b>\n<b>Device ID:</b> <code>{device_id}</code>\n<b>Code:</b> <code>{code}</code>"
        send_telegram_msg(msg)
    elif registered_device != device_id:
        conn.close()
        return jsonify({"valid": False, "message": "Code is bound to another device."}), 403

    conn.close()
    return jsonify({"valid": True, "message": "Activation successful!", "device_id": device_id})

@app.route("/revoke", methods=["POST"])
def revoke_code():
    """Revokes a 10-digit activation code"""
    data = request.json or {}
    code = data.get("code")
    if not code:
        return jsonify({"status": "error", "message": "Missing code"}), 400

    conn = sqlite3.connect("licenses.db")
    c = conn.cursor()
    c.execute("UPDATE codes SET is_active = 0 WHERE code = ?", (code,))
    conn.commit()
    conn.close()

    send_telegram_msg(f"<b>🚫 Code Revoked:</b> <code>{code}</code>")
    return jsonify({"status": "success", "message": f"Code {code} revoked."})

if __name__ == "__main__":
    print("Starting Lapak 10-Digit License Server on port 5000...")
    app.run(host="0.0.0.0", port=5000)
