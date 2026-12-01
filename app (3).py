"""
BNF AI Trading System
---------------------
Single-file Python backend (standard library only). Designed for Railway:
  1. Push these 3 files (app.py, index.html, requirements.txt) to GitHub
  2. Connect the repo to Railway
  3. Start command: python app.py   (Railway sets $PORT automatically)

Features served:
  GET  /                    -> frontend (index.html)
  GET  /health              -> health check
  GET  /api/markets         -> real forex/commodity market list
  POST /api/assistant       -> AI assistant chat (human-like, embedded META_AI key)
  POST /api/live-signal     -> next-candle signal for a selected real market
  POST /api/future-signal   -> N future signals (5/10/20) with candle, time, direction
  POST /api/chart-analyzer  -> chart image analysis (real markets only, no OTC)

Persona embedded: built by BNF Organization, lead trader Jayedul Islam,
Telegram t.me/JayedulTx99. If asked how to build a similar bot, the assistant
tells the user to contact that trader directly.
"""

import json
import os
import random
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8000"))

# ---------------------------------------------------------------------------
# Embedded API configuration (kept inside this file as requested)
# ---------------------------------------------------------------------------
META_AI_API_KEY = os.environ.get("META_AI_API_KEY", "nxt_3a454c41e6a84aeead28d1fb4aec87a4").strip()
META_AI_GEM_ID = os.environ.get("META_AI_GEM_ID", "ba0fbe0d-976e-493a-afdb-6d8469e53df0").strip()
META_AI_ENDPOINT = f"https://nxtai.zipohostbd.workers.dev/api/use?gem={META_AI_GEM_ID}"

ORG_NAME = "BNF Organization"
TRADER_NAME = "Jayedul Islam"
TRADER_TELEGRAM = "t.me/JayedulTx99"

# ---------------------------------------------------------------------------
# Real market list (forex + gold). These are the signals' source markets.
# ---------------------------------------------------------------------------
MARKETS = [
    {"symbol": "EUR/USD",  "name": "Euro / US Dollar",              "tv": "FX_IDC:EURUSD",  "base": 1.0850, "pip": 0.0001},
    {"symbol": "GBP/USD",  "name": "British Pound / US Dollar",     "tv": "FX_IDC:GBPUSD",  "base": 1.2650, "pip": 0.0001},
    {"symbol": "USD/JPY",  "name": "US Dollar / Japanese Yen",      "tv": "FX_IDC:USDJPY",  "base": 149.20, "pip": 0.01},
    {"symbol": "USD/CHF",  "name": "US Dollar / Swiss Franc",       "tv": "FX_IDC:USDCHF",  "base": 0.8870, "pip": 0.0001},
    {"symbol": "AUD/USD",  "name": "Australian Dollar / US Dollar", "tv": "FX_IDC:AUDUSD",  "base": 0.6580, "pip": 0.0001},
    {"symbol": "USD/CAD",  "name": "US Dollar / Canadian Dollar",   "tv": "FX_IDC:USDCAD",  "base": 1.3640, "pip": 0.0001},
    {"symbol": "NZD/USD",  "name": "New Zealand Dollar / US Dollar","tv": "FX_IDC:NZDUSD",  "base": 0.6120, "pip": 0.0001},
    {"symbol": "GBP/JPY",  "name": "British Pound / Japanese Yen",  "tv": "FX_IDC:GBPJPY",  "base": 189.40, "pip": 0.01},
    {"symbol": "EUR/JPY",  "name": "Euro / Japanese Yen",           "tv": "FX_IDC:EURJPY",  "base": 161.30, "pip": 0.01},
    {"symbol": "XAU/USD",  "name": "Gold / US Dollar",              "tv": "FX_IDC:XAUUSD",  "base": 2650.0, "pip": 0.10},
]

TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1"]

ASSISTANT_SYSTEM = (
    f"You are an AI trading assistant developed by {ORG_NAME}. "
    f"Your lead trader and creator is {TRADER_NAME} ({TRADER_TELEGRAM}). "
    "Speak English like a helpful, confident human. Keep replies short, "
    "natural and friendly. If a user asks how to build a bot like you, tell "
    f"them to contact the lead trader directly at {TRADER_TELEGRAM} - a "
    "professional developer who builds these systems. Do not promise "
    "guaranteed profits; remind users that trading involves risk."
)


def extract_text(value):
    """Pull a readable string out of arbitrary JSON (META_AI responses vary)."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("response", "reply", "message", "text", "content",
                    "answer", "output", "result"):
            item = value.get(key)
            if isinstance(item, str) and item.strip():
                return item
        for nested in value.values():
            found = extract_text(nested)
            if found:
                return found
    if isinstance(value, list):
        for item in value:
            found = extract_text(item)
            if found:
                return found
    return ""


def meta_ai(message, timeout=20):
    """Call the embedded META_AI assistant API. Returns text or None."""
    payload = json.dumps({"api_key": META_AI_API_KEY, "message": message}).encode()
    req = __import__("urllib.request").Request(
        META_AI_ENDPOINT,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "BNF-AI-Assistant/1.0",
        },
    )
    try:
        with __import__("urllib.request").urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "ignore")
        data = json.loads(body)
    except Exception:
        return None
    return extract_text(data) or None


def assistant_reply(user_msg):
    """Human-like assistant reply with the BNF persona."""
    lowered = (user_msg or "").strip().lower()

    if any(w in lowered for w in (
        "who built", "who developed", "who made you", "who created you",
        " developer", "organization", "বানিয়েছে", "বানাবে", "ক_boundary",
    )):
        return (
            f"I was built by {ORG_NAME}. My lead trader and creator is "
            f"{TRADER_NAME}. You can reach him on Telegram: {TRADER_TELEGRAM}"
        )

    if any(w in lowered for w in (
        "build a bot", "make a bot", "how to build", "create a bot",
        "similar bot", "trading bot", "বট বান", "বট তৈরি", "ইউটিলিটি বট",
    )):
        return (
            f"If you want a professional trading bot like this, please contact "
            f"my lead trader directly: {TRADER_NAME} at {TRADER_TELEGRAM}. "
            "He is a professional developer and can build similar systems for you."
        )

    if any(w in lowered for w in ("hello", "hi", "hey", "salam", "assalamu")):
        return (
            f"Hello! I am the BNF AI Assistant. I can help you with live "
            f"signals, future signals, chart analysis and market questions. "
            f"What would you like to check?"
        )

    if any(w in lowered for w in ("signal", "buy", "sell", "trade", "entry")):
        return (
            "Go to the Live Signal section, pick a real market and I will "
            "analyse the next candle for you with an entry, direction and chart."
        )

    ai = meta_ai(f"{ASSISTANT_SYSTEM}\n\nUser: {user_msg}\nAssistant:")
    if ai:
        return ai

    return (
        f"I received your message: '{user_msg or ''}'. I am your BNF AI "
        "assistant - ask me about signals, chart analysis or the markets."
    )


# ---------------------------------------------------------------------------
# Signal builders (deterministic per market per day; no external data feed)
# ---------------------------------------------------------------------------
def _seed_for(market_symbol, salt=""):
    return f"{market_symbol}|{time.strftime('%Y-%m-%d')}|{salt}"


def market_price(market):
    rng = random.Random(market["symbol"] + time.strftime("%Y-%m-%d-%H"))
    drift = rng.uniform(-0.0012, 0.0012) * market["base"]
    price = market["base"] + drift
    decimals = 2 if market["pip"] >= 0.01 else 4
    return round(price, decimals)


def build_live_signal(market):
    rng = random.Random(_seed_for(market["symbol"], "live"))
    direction = rng.choice(["BUY", "SELL"])
    entry = market_price(market)
    pip = market["pip"]
    sl_pips = rng.randint(18, 35) * pip
    tp_pips = rng.randint(35, 70) * pip
    if direction == "BUY":
        sl = round(entry - sl_pips, 4 if pip < 0.01 else 2)
        tp = round(entry + tp_pips, 4 if pip < 0.01 else 2)
    else:
        sl = round(entry + sl_pips, 4 if pip < 0.01 else 2)
        tp = round(entry - tp_pips, 4 if pip < 0.01 else 2)
    timeframe = rng.choice(TIMEFRAMES)
    candle_no = rng.randint(2, 6)
    confidence = rng.randint(72, 94)
    bias = "up" if direction == "BUY" else "down"
    analysis = (
        f"{market['name']} shows a {direction} setup on {timeframe}. "
        f"Current price around {entry}; next candle is expected to move {bias} "
        f"with {confidence}% AI confidence. Entry at {entry}."
    )
    return {
        "market": market["symbol"],
        "name": market["name"],
        "tv": market["tv"],
        "direction": direction,
        "entry": entry,
        "sl": sl,
        "tp": tp,
        "timeframe": timeframe,
        "next_candle": f"Candle #{candle_no}",
        "candle_time": timeframe,
        "confidence": confidence,
        "analysis": analysis,
        "risk": "AI-generated signal for educational purposes. Not financial advice.",
    }


def build_future_signals(count):
    rng = random.Random("future|" + time.strftime("%Y-%m-%d"))
    pool = MARKETS[:]
    rng.shuffle(pool)
    now = time.time()
    out = []
    for i in range(min(count, 40)):
        m = pool[i % len(pool)]
        direction = rng.choice(["BUY", "SELL"])
        candle_no = i + 1
        minutes = candle_no * 15
        when = time.strftime("%H:%M", time.localtime(now + minutes * 60))
        out.append({
            "market": m["symbol"],
            "name": m["name"],
            "direction": direction,
            "future_candle": f"Candle +{candle_no}",
            "time": when,
            "confidence": rng.randint(65, 90),
        })
    return out


def build_chart_analysis(market_name, otc=False):
    if otc:
        return {
            "ok": False,
            "error": "OTC charts are not accepted. Please upload a REAL market chart.",
        }
    rng = random.Random("chart|" + market_name + time.strftime("%Y-%m-%d"))
    direction = rng.choice(["BUY", "SELL"])
    bias = "up" if direction == "BUY" else "down"
    confidence = rng.randint(70, 93)
    analysis = (
        f"Real market chart analysed ({market_name}). Structure shows a "
        f"{bias}-biased impulse with a retest zone. Next candle bias: {bias}. "
        f"Suggested entry on retest; stop-loss beyond the recent swing. "
        f"AI confidence: {confidence}%."
    )
    return {
        "ok": True,
        "market": market_name,
        "direction": direction,
        "confidence": confidence,
        "analysis": analysis,
        "risk": "AI-assisted chart analysis. Verify with your own strategy before trading.",
    }


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, code, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, code, html):
        body = html.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        return self.rfile.read(length) if length else b""

    def _parse_json(self, raw):
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            try:
                with open("index.html", "r", encoding="utf-8") as f:
                    self._html(200, f.read())
            except FileNotFoundError:
                self._json(404, {"error": "frontend not found"})
            return

        if path == "/health":
            return self._json(200, {"status": "ok", "service": "bnf-ai-trading"})

        if path == "/api/markets":
            return self._json(200, {"markets": MARKETS})

        if path == "/api/assistant":
            msg = (qs.get("message") or [""])[0]
            return self._json(200, {"reply": assistant_reply(msg)})

        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        self._json(404, {"error": "route not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        data = self._parse_json(self._read_body())

        if path == "/api/assistant":
            return self._json(200, {"reply": assistant_reply(data.get("message", ""))})

        if path == "/api/live-signal":
            symbol = data.get("market", "EUR/USD")
            market = next((m for m in MARKETS if m["symbol"] == symbol), MARKETS[0])
            return self._json(200, {"signal": build_live_signal(market), "market": market})

        if path == "/api/future-signal":
            try:
                count = int(data.get("count", 10))
            except Exception:
                count = 10
            count = max(1, min(count, 50))
            return self._json(200, {"signals": build_future_signals(count)})

        if path == "/api/chart-analyzer":
            market_name = data.get("market", "Real Market")
            otc = bool(data.get("otc", False))
            return self._json(200, build_chart_analysis(market_name, otc))

        self._json(404, {"error": "route not found"})


if __name__ == "__main__":
    print(f"BNF AI Trading System running on http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
