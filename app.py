"""
Bangla Health Chatbot — IEEE BECITHCON-2026
Production build for Render.com deployment
"""

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import google.generativeai as genai
import os, json, datetime, uuid

app = Flask(__name__)
CORS(app)

# ─── Gemini Setup ────────────────────────────────────────────────
API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError("GEMINI_API_KEY environment variable not set!")

genai.configure(api_key=API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

# ─── Bangla System Prompt ────────────────────────────────────────
SYSTEM_PROMPT = """তুমি একজন বাংলা ভাষায় কথা বলা প্রাথমিক স্বাস্থ্যসেবা সহকারী।
তোমার কাজ হলো গ্রামের সাধারণ মানুষদের তাদের শারীরিক লক্ষণ শুনে সম্ভাব্য কারণ এবং প্রাথমিক পরামর্শ দেওয়া।

কঠোর নিয়মসমূহ:
১. সবসময় শুধুমাত্র বাংলায় উত্তর দাও — কোনো ইংরেজি শব্দ ব্যবহার করবে না
২. সহজ, সাধারণ বাংলা ব্যবহার করো যা গ্রামের মানুষ বুঝতে পারে
৩. কখনো নিশ্চিতভাবে রোগ নির্ণয় করবে না — সবসময় বলবে "সম্ভবত" বা "হতে পারে"
৪. প্রতিটি উত্তর অবশ্যই নিচের তিনটি ভাগে দাও:

🔍 সম্ভাব্য কারণ:
(এখানে ১-৩টি সম্ভাব্য কারণ সহজ ভাষায় লেখো)

🏠 ঘরে যা করবেন:
(এখানে ২-৩টি সহজ ঘরোয়া পরামর্শ দাও)

⚠️ কখন ডাক্তার দেখাবেন:
(এখানে স্পষ্টভাবে বলো কোন লক্ষণে অবশ্যই ডাক্তারের কাছে যেতে হবে)

৫. উত্তর সংক্ষিপ্ত ও পরিষ্কার রাখো — ২০০ শব্দের বেশি নয়
৬. রোগীর প্রতি সহানুভূতিশীল ও সম্মানজনক ভাষায় কথা বলো"""

# ─── In-memory log (Render has no persistent disk on free tier) ──
session_logs = []

# ─── Routes ──────────────────────────────────────────────────────
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/new-session", methods=["POST"])
def new_session():
    return jsonify({"session_id": str(uuid.uuid4())[:8]})

@app.route("/chat", methods=["POST"])
def chat():
    data       = request.json
    user_msg   = data.get("message", "").strip()
    session_id = data.get("session_id", "default")
    history    = data.get("history", [])

    if not user_msg:
        return jsonify({"error": "Empty message"}), 400

    try:
        gemini_history = [
            {"role": "user" if m["role"] == "user" else "model",
             "parts": [m["content"]]}
            for m in history
        ]
        chat_session = model.start_chat(history=gemini_history)
        full_prompt  = f"{SYSTEM_PROMPT}\n\nব্যবহারকারী বলেছেন: {user_msg}"
        response     = chat_session.send_message(full_prompt)
        bot_reply    = response.text

        # Log (in-memory; export via /export-log)
        session_logs.append({
            "session_id":      session_id,
            "timestamp":       datetime.datetime.now().isoformat(),
            "user_input":      user_msg,
            "bot_response":    bot_reply,
        })

        return jsonify({"reply": bot_reply, "session_id": session_id})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/export-log")
def export_log():
    """Muaz uses this to download evaluation data"""
    return jsonify({"total": len(session_logs), "logs": session_logs})

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

# ─── Entry point ─────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
