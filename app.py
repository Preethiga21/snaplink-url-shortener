#!/usr/bin/env python3
import os
import re
import sqlite3
import string
import secrets
from datetime import datetime
from urllib.parse import urlparse

from flask import Flask, request, redirect, render_template_string, url_for, flash, jsonify, abort

APP_TITLE = "SnapLink — URL Shortener"
DB_PATH = os.environ.get("DATABASE_PATH", "data.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(16))

# --- Database helpers ---
def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            long_url TEXT NOT NULL,
            created_at TEXT NOT NULL,
            clicks INTEGER NOT NULL DEFAULT 0,
            last_accessed TEXT
        )
    """)
    conn.commit()

def valid_url(url: str) -> bool:
    try:
        u = urlparse(url)
        if not u.scheme:
            # assume http if missing
            url = "http://" + url
            u = urlparse(url)
        return u.scheme in {"http", "https"} and bool(u.netloc)
    except Exception:
        return False

def normalize_url(url: str) -> str:
    # add scheme if missing
    u = urlparse(url)
    if not u.scheme:
        url = "http://" + url
    return url

ALPHABET = string.ascii_letters + string.digits

def generate_code(n: int = 6) -> str:
    return ''.join(secrets.choice(ALPHABET) for _ in range(n))

def ensure_unique_code(code: str) -> str:
    conn = get_db()
    while True:
        cur = conn.execute("SELECT 1 FROM links WHERE code = ?", (code,))
        if cur.fetchone() is None:
            return code
        code = generate_code(len(code))

# --- Templates ---
BASE_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ title }}</title>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 128 128'><text y='.9em' font-size='96'>🔗</text></svg>">
  <script src="https://cdn.tailwindcss.com"></script>
  <script defer src="https://unpkg.com/alpinejs@3.x.x/dist/cdn.min.js"></script>
</head>
<body class="bg-slate-50 text-slate-800">
  <div class="max-w-4xl mx-auto p-6">
    <header class="flex items-center justify-between mb-6">
      <h1 class="text-2xl md:text-3xl font-bold">🔗 SnapLink</h1>
      <nav class="text-sm">
        <a href="{{ url_for('index') }}" class="hover:underline">Home</a>
        <span class="mx-2 text-slate-400">•</span>
        <a href="https://github.com" class="hover:underline" target="_blank" rel="noreferrer">GitHub</a>
      </nav>
    </header>
    {% with messages = get_flashed_messages() %}
      {% if messages %}
        <div class="mb-4">
          {% for m in messages %}
            <div class="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-emerald-800">{{ m }}</div>
          {% endfor %}
        </div>
      {% endif %}
    {% endwith %}
    {{ content|safe }}
    <footer class="mt-12 text-xs text-slate-500">
      <p>Built with Flask + SQLite. 🧪 For demo use; not rate-limited.</p>
    </footer>
  </div>
</body>
</html>
"""

INDEX_HTML = """
{% set content %}
  <section class="grid gap-6 md:grid-cols-3">
    <div class="md:col-span-2">
      <div class="bg-white shadow-sm rounded-2xl p-6 border border-slate-200">
        <h2 class="font-semibold text-lg mb-4">Shorten a URL</h2>
        <form method="post" action="{{ url_for('shorten') }}" class="grid gap-3" x-data="{custom:false}">
          <label class="text-sm">Long URL</label>
          <input name="long_url" required placeholder="https://example.com/very/long/link" class="px-3 py-2 rounded-xl border border-slate-300 focus:outline-none focus:ring w-full">
          
          <div class="flex items-center gap-2 mt-1">
            <input type="checkbox" id="custom" x-model="custom" class="h-4 w-4">
            <label for="custom" class="text-sm">Use custom alias</label>
          </div>
          
          <div x-show="custom" x-transition>
            <label class="text-sm mt-2">Custom short code (a–z, A–Z, 0–9, 3–30 chars)</label>
            <input name="custom_code" pattern="[A-Za-z0-9]{3,30}" placeholder="my-alias" class="px-3 py-2 rounded-xl border border-slate-300 focus:outline-none focus:ring w-full">
          </div>

          <button class="mt-2 bg-slate-900 text-white rounded-xl px-4 py-2 hover:bg-black">Shorten</button>
        </form>
      </div>
    </div>

    <div class="md:col-span-1">
      <div class="bg-white shadow-sm rounded-2xl p-6 border border-slate-200">
        <h2 class="font-semibold text-lg mb-4">Recent Links</h2>
        {% if links %}
          <ul class="space-y-3">
            {% for row in links %}
              <li class="text-sm">
                <div class="font-mono">
                  <a class="underline" href="{{ request.host_url }}{{ row['code'] }}" target="_blank">{{ request.host_url }}{{ row['code'] }}</a>
                </div>
                <div class="truncate text-slate-500">{{ row['long_url'] }}</div>
                <div class="text-xs text-slate-400">Clicks: {{ row['clicks'] }} · Created: {{ row['created_at'] }}</div>
              </li>
            {% endfor %}
          </ul>
        {% else %}
          <p class="text-sm text-slate-500">No links yet. Create your first one!</p>
        {% endif %}
      </div>
    </div>
  </section>

  {% if created %}
  <section class="mt-6">
    <div class="bg-white shadow-sm rounded-2xl p-6 border border-slate-200">
      <h2 class="font-semibold text-lg mb-2">Your Short Link</h2>
      <div class="flex flex-col md:flex-row md:items-center gap-3">
        <input id="shortUrl" readonly class="px-3 py-2 rounded-xl border border-slate-300 w-full font-mono" value="{{ request.host_url }}{{ created['code'] }}">
        <button onclick="navigator.clipboard.writeText(document.getElementById('shortUrl').value)" class="bg-slate-900 text-white rounded-xl px-4 py-2 hover:bg-black">Copy</button>
        <a href="{{ url_for('stats', code=created['code']) }}" class="rounded-xl border px-4 py-2 hover:bg-slate-50">View Stats</a>
      </div>
      <div class="mt-4">
        <img class="border rounded-xl p-2" alt="QR" src="https://api.qrserver.com/v1/create-qr-code/?size=160x160&data={{ request.host_url }}{{ created['code'] }}">
      </div>
    </div>
  </section>
  {% endif %}
{% endset %}
{% set title = APP_TITLE %}
""" + BASE_HTML

STATS_HTML = """
{% set content %}
  <div class="bg-white shadow-sm rounded-2xl p-6 border border-slate-200">
    <h2 class="font-semibold text-lg mb-4">Stats for <span class="font-mono">{{ code }}</span></h2>
    <div class="grid md:grid-cols-2 gap-6">
      <div>
        <p class="text-sm"><span class="font-semibold">Short URL:</span> <a class="underline font-mono" href="{{ request.host_url }}{{ code }}" target="_blank">{{ request.host_url }}{{ code }}</a></p>
        <p class="text-sm mt-1"><span class="font-semibold">Destination:</span> <span class="break-words">{{ row['long_url'] }}</span></p>
        <p class="text-sm mt-1"><span class="font-semibold">Created:</span> {{ row['created_at'] }}</p>
        <p class="text-sm mt-1"><span class="font-semibold">Clicks:</span> {{ row['clicks'] }}</p>
        <p class="text-sm mt-1"><span class="font-semibold">Last Accessed:</span> {{ row['last_accessed'] or '—' }}</p>
      </div>
      <div class="flex items-center justify-center">
        <img class="border rounded-xl p-2" alt="QR" src="https://api.qrserver.com/v1/create-qr-code/?size=200x200&data={{ request.host_url }}{{ code }}">
      </div>
    </div>
  </div>
{% endset %}
{% set title = 'Stats — ' + code %}
""" + BASE_HTML

NOT_FOUND_HTML = """
{% set content %}
  <div class="bg-white shadow-sm rounded-2xl p-6 border border-red-200">
    <h2 class="font-semibold text-lg mb-2">Link not found</h2>
    <p class="text-sm text-slate-600">We couldn't find a link for this code. It may have been deleted or never existed.</p>
    <a href="{{ url_for('index') }}" class="inline-block mt-3 rounded-xl border px-4 py-2 hover:bg-slate-50">Go Home</a>
  </div>
{% endset %}
{% set title = 'Not Found' %}
""" + BASE_HTML

# --- Routes ---
@app.route("/", methods=["GET"])
def index():
    conn = get_db()
    cur = conn.execute("SELECT code, long_url, clicks, created_at FROM links ORDER BY id DESC LIMIT 10")
    links = cur.fetchall()
    created = None
    code = request.args.get("created")
    if code:
        cur2 = conn.execute("SELECT * FROM links WHERE code = ?", (code,))
        created = cur2.fetchone()
    return render_template_string(INDEX_HTML, APP_TITLE=APP_TITLE, links=links, created=created)

@app.route("/shorten", methods=["POST"])
def shorten():
    long_url = (request.form.get("long_url") or "").strip()
    custom_code = (request.form.get("custom_code") or "").strip()

    if not long_url:
        flash("Please provide a URL.")
        return redirect(url_for("index"))

    long_url = normalize_url(long_url)
    if not valid_url(long_url):
        flash("Please provide a valid URL (http/https).")
        return redirect(url_for("index"))

    if custom_code:
        if not re.fullmatch(r"[A-Za-z0-9]{3,30}", custom_code):
            flash("Custom code must be 3–30 characters (A–Z, a–z, 0–9).")
            return redirect(url_for("index"))
        code = custom_code
    else:
        code = generate_code(6)

    code = ensure_unique_code(code)

    conn = get_db()
    now = datetime.utcnow().isoformat(timespec="seconds")
    try:
        conn.execute(
            "INSERT INTO links (code, long_url, created_at) VALUES (?, ?, ?)",
            (code, long_url, now),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        flash("Alias already in use. Please choose another.")
        return redirect(url_for("index"))

    return redirect(url_for("index", created=code))

@app.route("/<code>", methods=["GET"])
def go(code):
    conn = get_db()
    cur = conn.execute("SELECT long_url, clicks FROM links WHERE code = ?", (code,))
    row = cur.fetchone()
    if row is None:
        return render_template_string(NOT_FOUND_HTML), 404
    conn.execute("UPDATE links SET clicks = ?, last_accessed = ? WHERE code = ?",
                 (row["clicks"] + 1, datetime.utcnow().isoformat(timespec='seconds'), code))
    conn.commit()
    return redirect(row["long_url"], code=302)

@app.route("/stats/<code>", methods=["GET"])
def stats(code):
    conn = get_db()
    cur = conn.execute("SELECT * FROM links WHERE code = ?", (code,))
    row = cur.fetchone()
    if row is None:
        return render_template_string(NOT_FOUND_HTML), 404
    return render_template_string(STATS_HTML, code=code, row=row)

# simple API endpoints
@app.route("/api/shorten", methods=["POST"])
def api_shorten():
    data = request.get_json(force=True, silent=True) or {}
    long_url = normalize_url((data.get("long_url") or "").strip())
    custom_code = (data.get("custom_code") or "").strip()

    if not valid_url(long_url):
        return jsonify({"error": "Invalid URL"}), 400

    code = custom_code if custom_code else ensure_unique_code(generate_code(6))
    now = datetime.utcnow().isoformat(timespec="seconds")
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO links (code, long_url, created_at) VALUES (?, ?, ?)",
            (code, long_url, now),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify({"error": "Alias already in use"}), 409

    short_url = request.host_url + code
    return jsonify({"code": code, "short_url": short_url, "long_url": long_url})

@app.route("/api/expand/<code>", methods=["GET"])
def api_expand(code):
    conn = get_db()
    cur = conn.execute("SELECT long_url FROM links WHERE code = ?", (code,))
    row = cur.fetchone()
    if row is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"code": code, "long_url": row["long_url"]})

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
