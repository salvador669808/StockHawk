"""StockHawk prediction engine.

Pulls price history with yfinance and builds a simple trend forecast
(linear regression) plus moving averages and RSI.

This is a basic technical-analysis toy, NOT financial advice.
"""

import numpy as np
import pandas as pd
import yfinance as yf


def _rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def analyze(ticker, period="1y", horizon=5):
    """Download history and return a dict of results.

    Raises ValueError if the ticker has no data.
    """
    ticker = ticker.strip().upper()
    if not ticker:
        raise ValueError("Please enter a ticker symbol.")

    df = yf.Ticker(ticker).history(period=period)
    if df is None or df.empty or len(df) < 30:
        raise ValueError(f"Not enough data found for '{ticker}'.")

    df.index = df.index.tz_localize(None)
    close = df["Close"]

    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    rsi = _rsi(close)

    # Linear trend over the last ~60 trading days
    window = min(60, len(close))
    y = close.values[-window:]
    x = np.arange(window)
    slope, intercept = np.polyfit(x, y, 1)
    future_x = np.arange(window, window + horizon)
    forecast = slope * future_x + intercept
    forecast_dates = pd.bdate_range(close.index[-1] + pd.Timedelta(days=1), periods=horizon)

    last_price = float(close.iloc[-1])
    last_rsi = float(rsi.iloc[-1]) if not np.isnan(rsi.iloc[-1]) else None
    last_sma20 = float(sma20.iloc[-1]) if not np.isnan(sma20.iloc[-1]) else None
    last_sma50 = float(sma50.iloc[-1]) if not np.isnan(sma50.iloc[-1]) else None

    # Simple scoring signal
    score = 0
    if slope > 0:
        score += 1
    else:
        score -= 1
    if last_sma20 is not None:
        score += 1 if last_price > last_sma20 else -1
    if last_sma20 is not None and last_sma50 is not None:
        score += 1 if last_sma20 > last_sma50 else -1
    if last_rsi is not None:
        if last_rsi > 70:
            score -= 1  # overbought
        elif last_rsi < 30:
            score += 1  # oversold

    if score >= 2:
        outlook = "Bullish"
    elif score <= -2:
        outlook = "Bearish"
    else:
        outlook = "Neutral"

    return {
        "ticker": ticker,
        "history": df,
        "sma20": sma20,
        "sma50": sma50,
        "last_price": last_price,
        "rsi": last_rsi,
        "sma20_last": last_sma20,
        "sma50_last": last_sma50,
        "slope_per_day": float(slope),
        "forecast_dates": list(forecast_dates),
        "forecast_prices": [float(v) for v in forecast],
        "outlook": outlook,
        "score": score,
    }


def summary_text(r):
    """Plain-text summary of a result (also used as chatbot context)."""
    lines = [
        f"Ticker: {r['ticker']}",
        f"Last close: ${r['last_price']:.2f}",
        f"Outlook: {r['outlook']} (score {r['score']})",
        f"Trend slope: {r['slope_per_day']:+.3f} $/day",
    ]
    if r["rsi"] is not None:
        lines.append(f"RSI(14): {r['rsi']:.1f}")
    if r["sma20_last"] is not None:
        lines.append(f"SMA20: ${r['sma20_last']:.2f}")
    if r["sma50_last"] is not None:
        lines.append(f"SMA50: ${r['sma50_last']:.2f}")
    lines.append("")
    lines.append("Forecast:")
    for d, p in zip(r["forecast_dates"], r["forecast_prices"]):
        lines.append(f"  {d.strftime('%a %b %d')}: ${p:.2f}")
    lines.append("")
    lines.append("Not financial advice. Trend lines can't predict real markets.")
    return "\n".join(lines)
"""StockHawk chatbot.

Uses Claude if the `anthropic` package is installed and an API key is found
(either the ANTHROPIC_API_KEY environment variable or a file called
api_key.txt next to this script). Otherwise it falls back to a simple
built-in helper that explains the current analysis.
"""

import os

try:
    import anthropic
except ImportError:  # package not installed
    anthropic = None

MODEL = "claude-sonnet-5-5"

SYSTEM_PROMPT = (
    "You are StockHawk, a friendly assistant inside a small stock-trend app. "
    "You explain technical indicators (moving averages, RSI, trend lines) and "
    "the analysis shown to the user. You are not a financial advisor: never "
    "promise returns, remind the user briefly that forecasts are unreliable "
    "when relevant, and keep answers short and clear."
)


def _load_key():
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key:
        return key.strip()
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "api_key.txt")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    return None


class StockHawkBot:
    def __init__(self):
        self.context = ""
        self.history = []
        key = _load_key()
        self.client = None
        if anthropic is not None and key:
            self.client = anthropic.Anthropic(api_key=key)

    @property
    def mode(self):
        return "Claude" if self.client else "Basic"

    def set_context(self, text):
        self.context = text

    def ask(self, message):
        if self.client:
            try:
                return self._ask_claude(message)
            except Exception as e:  # network, bad key, etc.
                return f"(AI error: {e})\n\n" + self._basic(message)
        return self._basic(message)

    def _ask_claude(self, message):
        self.history.append({"role": "user", "content": message})
        system = SYSTEM_PROMPT
        if self.context:
            system += "\n\nCurrent analysis shown to the user:\n" + self.context
        resp = self.client.messages.create(
            model=MODEL,
            max_tokens=600,
            system=system,
            messages=self.history[-12:],
        )
        reply = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        self.history.append({"role": "assistant", "content": reply})
        return reply

    def _basic(self, message):
        m = message.lower()
        if "rsi" in m:
            return ("RSI (Relative Strength Index) measures recent momentum from 0-100. "
                    "Above 70 is often called overbought, below 30 oversold. "
                    "It's a hint, not a guarantee.")
        if "sma" in m or "moving average" in m:
            return ("A moving average smooths price over N days. When the short one "
                    "(SMA20) is above the long one (SMA50), the trend is often considered up.")
        if any(w in m for w in ("buy", "sell", "invest", "should i")):
            return ("I can't tell you what to buy or sell, and this app's forecast is "
                    "just a trend line. Consider doing your own research or talking to a "
                    "licensed financial advisor.")
        if any(w in m for w in ("predict", "forecast", "outlook", "tomorrow", "next")):
            if self.context:
                return "Here's the current analysis:\n\n" + self.context
            return "Analyze a ticker first, then ask me about it."
        if "how" in m and "work" in m:
            return ("StockHawk fits a straight line to the last ~60 trading days, extends it "
                    "forward, and combines it with SMA20/SMA50 and RSI into a simple "
                    "Bullish/Neutral/Bearish score.")
        return ("In basic mode I can explain RSI, moving averages, and the current forecast. "
                "Add an Anthropic API key (see README) for full AI chat.")
