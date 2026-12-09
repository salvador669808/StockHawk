"""StockHawk chatbot.

Uses Claude if the `anthropic` package is installed and an API key is found
(either the ANTHROPIC_API_KEY environment variable / Streamlit secret, or a
file called api_key.txt next to this script). Otherwise it falls back to a
simple built-in helper that explains the current analysis.

Extra: type "explain <term>" (for example "explain RSI") for a beginner-friendly
explanation of a term.
"""

import os
import re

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

EXPLAIN_TEMPLATE = (
    'Explain "{term}" to a complete beginner in plain everyday language: a one-sentence '
    "definition and one simple analogy. Keep it under 100 words."
)

# Short beginner explanations used by "explain <term>" in Basic mode
EXPLAIN = {
    "rsi": ("RSI (Relative Strength Index) is a score from 0 to 100 showing how fast a price "
            "has been rising or falling lately. Think of a runner's pulse: very high means "
            "they've been sprinting and may need to slow down, very low means they've been "
            "resting. Above 70 is often called overbought, below 30 oversold. It's a hint, "
            "not a guarantee."),
    "sma": ("A moving average (SMA) is the average price over the last N days. It smooths out "
            "daily jumps, like judging a student by their whole semester instead of one test. "
            "When the short one (SMA20) is above the long one (SMA50), the trend is often "
            "considered up."),
    "trend": ("The trend line is a straight line drawn through the last ~60 trading days. Its "
              "slope shows how many dollars per day the price has been drifting up or down, "
              "like drawing a line through scattered dots to see which way they lean."),
    "bullish": ("Bullish means expecting prices to go up, bearish means expecting them to go "
                "down. A bull thrusts its horns up, a bear swipes its paws down. In StockHawk, "
                "Bullish means most signals point up, Bearish means most point down, and "
                "Neutral means they disagree."),
    "volatility": ("Volatility is how much a price jumps around. A calm stock is like a quiet "
                   "lake, a volatile one is like a stormy sea. More volatility means bigger "
                   "possible gains but also bigger possible losses."),
    "forecast": ("StockHawk fits a straight line to the last ~60 trading days and extends it "
                 "forward a few days (the dotted line). It's like guessing where a rolling "
                 "ball will end up by assuming it keeps going the same way. It can't see news "
                 "or surprises."),
}

_ALIASES = {
    "rsi": ["rsi", "relative strength", "overbought", "oversold"],
    "sma": ["sma", "moving average", "moving averages"],
    "trend": ["trend", "trend line", "trendline", "slope"],
    "bullish": ["bullish", "bearish", "bull", "bear"],
    "volatility": ["volatility", "volatile"],
    "forecast": ["forecast", "prediction", "predict"],
}

_EXPLAIN_RE = re.compile(
    r"^\s*(?:please\s+)?(?:explain|define|describe)\s+(?:the\s+|a\s+|an\s+)?(.+?)\s*[?.!]*\s*$",
    re.IGNORECASE,
)

# Buttons shown by the Streamlit app (label, text sent to the bot)
QUICK_QUESTIONS = [
    ("Explain RSI", "explain RSI"),
    ("Explain moving avg", "explain moving average"),
    ("Explain bullish", "explain bullish"),
    ("Explain volatility", "explain volatility"),
]


def _has(text, alias):
    return re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text) is not None


def _find_term(text):
    t = text.lower()
    for key, aliases in _ALIASES.items():
        if any(_has(t, a) for a in aliases):
            return key
    return None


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

    def set_result(self, result):
        """Kept so the app can pass the analysis; the original bot only uses the text context."""
        pass

    def ask(self, message):
        explain = _EXPLAIN_RE.match(message)
        if explain:
            term = explain.group(1).strip()
            if self.client:
                try:
                    return self._ask_claude(EXPLAIN_TEMPLATE.format(term=term))
                except Exception as e:
                    return f"(AI error: {e})\n\n" + self._explain(term)
            return self._explain(term)

        if self.client:
            try:
                return self._ask_claude(message)
            except Exception as e:  # network, bad key, etc.
                return f"(AI error: {e})\n\n" + self._basic(message)
        return self._basic(message)

    def _explain(self, term):
        key = _find_term(term)
        if key:
            return EXPLAIN[key]
        return (f'I don\'t have "{term}" in basic mode yet. I can explain: RSI, moving average, '
                "trend line, bullish/bearish, volatility, and the forecast. Add an Anthropic "
                "API key to explain almost anything.")

    def _ask_claude(self, message):
        self.history.append({"role": "user", "content": message})
        system = SYSTEM_PROMPT
        if self.context:
            system += "\n\nCurrent analysis shown to the user:\n" + self.context
        msgs = self.history[-12:]
        while msgs and msgs[0]["role"] != "user":
            msgs = msgs[1:]
        try:
            resp = self.client.messages.create(
                model=MODEL, max_tokens=600, system=system, messages=msgs
            )
        except Exception:
            self.history.pop()
            raise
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
                'Try "explain RSI". Add an Anthropic API key (see README) for full AI chat.')
