"""StockHawk chatbot - a beginner-friendly stock guide.

Two modes:
  * Claude mode: used when the `anthropic` package is installed and an API key
    is found (ANTHROPIC_API_KEY environment variable / Streamlit secret, or a
    local api_key.txt file next to this script).
  * Basic mode: no key needed. Uses a built-in glossary that explains
    common terms (RSI, moving averages, P/E, ...) in plain English and ties
    them to the analysis currently on screen.
"""

import os
import re

try:
    import anthropic
except ImportError:  # package not installed
    anthropic = None

MODEL = "claude-sonnet-5-5"

SYSTEM_PROMPT = (
    "You are StockHawk, a friendly guide inside a small stock-trend app, talking "
    "mostly to complete beginners. Rules: explain in plain everyday language with "
    "short sentences; never use jargon without defining it; use one simple, "
    "concrete analogy when explaining a concept; connect the idea to the numbers "
    "in the user's current analysis when they are available; keep answers under "
    "about 150 words unless asked for more; use a short bulleted list only when it "
    "really helps; end with one natural follow-up question the user could ask. "
    "If the user asks for it simpler, go simpler (explain like they are 10). "
    "Never tell the user to buy or sell anything, never promise returns, and say "
    "plainly when something is uncertain. You are not a financial advisor."
)

# ---------------------------------------------------------------------------
# Beginner glossary (used in Basic mode, and for the quick-question buttons)
# ---------------------------------------------------------------------------
GLOSSARY = {
    "rsi": {
        "name": "RSI (Relative Strength Index)",
        "aliases": ["rsi", "relative strength", "overbought", "oversold"],
        "simple": "RSI is a score from 0 to 100 that shows how fast a stock's price has been rising or falling lately.",
        "analogy": "Think of a runner's pulse. A very high pulse means they've been sprinting and may need to slow down. A very low pulse means they've been resting and may be ready to move again.",
        "read": "Above 70 is called overbought (the price rose quickly and might cool off). Below 30 is called oversold (the price fell quickly and might bounce). Between 30 and 70 is the normal middle.",
        "caveat": "It's a hint, not a promise. A stock can stay overbought for weeks.",
    },
    "sma": {
        "name": "Moving average (SMA)",
        "aliases": ["sma", "moving average", "moving averages", "20 day", "50 day"],
        "simple": "A moving average is the average price over the last N days. It smooths out the daily jumps so you can see the bigger direction.",
        "analogy": "It's like judging a student by their average grade over the whole semester instead of one bad test.",
        "read": "StockHawk shows a 20-day line (short-term) and a 50-day line (longer-term). When the short line is above the long line, recent prices are stronger than before, which people often read as an uptrend. Below it means the opposite.",
        "caveat": "Averages look backwards, so they react after a move has already started.",
    },
    "trend": {
        "name": "Trend line and slope",
        "aliases": ["trend line", "trendline", "slope", "linear regression", "regression"],
        "simple": "StockHawk draws one straight line through the last ~60 trading days. The slope tells you how many dollars per day the price has drifted up or down along that line.",
        "analogy": "It's like drawing a line through scattered dots on graph paper to see which way they lean.",
        "read": "A positive slope means the price has been drifting up. A negative slope means drifting down.",
        "caveat": "A straight line can't see surprises like earnings news or market shocks.",
    },
    "bull_bear": {
        "name": "Bullish vs. bearish",
        "aliases": ["bullish", "bearish", "bull market", "bear market", "bull", "bear"],
        "simple": "Bullish means expecting prices to go up. Bearish means expecting prices to go down.",
        "analogy": "A bull attacks by thrusting its horns up. A bear swipes its paws down.",
        "read": "In StockHawk, Bullish means most of the simple signals (trend, averages, RSI) point upward. Bearish means most point downward. Neutral means they disagree.",
        "caveat": "It describes how the chart looks right now, not what will happen.",
    },
    "volume": {
        "name": "Volume",
        "aliases": ["volume", "trading volume"],
        "simple": "Volume is how many shares were bought and sold in a day.",
        "analogy": "It's like how many people showed up at a store. A big sale with a huge crowd means lots of people care.",
        "read": "A big price move on high volume suggests many traders agree with it. A move on tiny volume is less convincing.",
        "caveat": "StockHawk doesn't use volume yet.",
    },
    "volatility": {
        "name": "Volatility",
        "aliases": ["volatility", "volatile"],
        "simple": "Volatility is how much a price jumps around. A calm stock moves a little each day. A volatile one swings a lot.",
        "analogy": "A calm lake versus a stormy sea.",
        "read": "More volatility means a bigger chance of big gains, but also big losses. Risk and volatility go together.",
        "caveat": "The more volatile a stock is, the less reliable any forecast of it is, including StockHawk's.",
    },
    "macd": {
        "name": "MACD",
        "aliases": ["macd"],
        "simple": "MACD compares two moving averages to show whether momentum is speeding up or slowing down.",
        "analogy": "It's like checking whether a car is accelerating or braking, not just how fast it's going.",
        "read": "When the MACD line crosses above its signal line, people see growing upward momentum. Below it, growing downward momentum.",
        "caveat": "StockHawk doesn't calculate MACD yet. It would be a good feature to add.",
    },
    "support_resistance": {
        "name": "Support and resistance",
        "aliases": ["support and resistance", "resistance", "support level", "resistance level"],
        "simple": "Support is a price where a stock has often stopped falling. Resistance is a price where it has often stopped rising.",
        "analogy": "Support is like a floor and resistance is like a ceiling.",
        "read": "If the price breaks through one of them, traders pay attention.",
        "caveat": "People draw these levels by eye on past charts, so they're more opinion than rule.",
    },
    "pe": {
        "name": "P/E ratio",
        "aliases": ["p/e", "pe ratio", "price to earnings", "price-to-earnings"],
        "simple": "P/E divides a stock's price by the company's yearly profit per share. It tells you how many dollars you pay for each $1 of profit.",
        "analogy": "If a lemonade stand makes $1 a year and costs $20 to buy, its P/E is 20.",
        "read": "A high P/E means investors expect growth (or the stock is pricey). A low P/E can mean it's cheap or that the company is struggling. Compare it with similar companies.",
        "caveat": "StockHawk only looks at price charts, not company profits.",
    },
    "market_cap": {
        "name": "Market cap",
        "aliases": ["market cap", "market capitalization"],
        "simple": "Market cap is the total value of a company: the share price times the number of shares.",
        "analogy": "It's the price tag if you could buy every single share.",
        "read": "Very large companies tend to move more slowly than small ones.",
        "caveat": "It tells you size, not quality.",
    },
    "dividend": {
        "name": "Dividend",
        "aliases": ["dividend", "dividends"],
        "simple": "A dividend is a share of profits that some companies pay to their stockholders, often every quarter.",
        "analogy": "It's like a thank-you payment for owning a piece of the company.",
        "read": "Not every company pays one. Fast-growing companies often reinvest their profits instead.",
        "caveat": "Companies can cut or stop dividends.",
    },
    "etf": {
        "name": "ETF",
        "aliases": ["etf", "etfs", "index fund"],
        "simple": "An ETF is a basket of many stocks that you can buy in one go, like a single package.",
        "analogy": "It's like buying a variety pack instead of picking single snacks.",
        "read": "Many ETFs track an index such as the S&P 500, which spreads your money across lots of companies.",
        "caveat": "Fees and what's inside the basket vary, so check before buying.",
    },
    "ticker": {
        "name": "Ticker symbol",
        "aliases": ["ticker", "ticker symbol"],
        "simple": "A ticker is the short code for a company on the stock market, like AAPL for Apple.",
        "analogy": "It's a nickname for the company's stock.",
        "read": "Type a ticker into StockHawk's sidebar to analyze that stock.",
        "caveat": "The same company can use different tickers on different exchanges.",
    },
    "forecast": {
        "name": "How the StockHawk forecast works",
        "aliases": ["forecast", "prediction", "predict", "how does it work", "how do you predict"],
        "simple": "StockHawk draws a straight line through the last ~60 trading days and extends it forward a few days. That's the dotted line on the chart.",
        "analogy": "It's like guessing where a rolling ball will end up by assuming it keeps going the same way.",
        "read": "It also looks at the two moving averages and the RSI, and turns everything into one score: Bullish, Neutral, or Bearish.",
        "caveat": "Real prices get pushed around by news and surprises, so treat the forecast as a learning tool, not a crystal ball.",
    },
    "stock": {
        "name": "What a stock is",
        "aliases": ["what is a stock", "what are stocks", "stock market", "what is the stock market"],
        "simple": "A stock is a small slice of ownership in a company. If the company does well, your slice may become worth more.",
        "analogy": "It's like owning one slice of a giant pizza.",
        "read": "Prices go up and down as people buy and sell those slices.",
        "caveat": "You can lose money, so never invest more than you can afford to lose.",
    },
}

# Prompts used by the quick-question buttons in the app
QUICK_QUESTIONS = [
    ("Explain RSI", "Explain RSI"),
    ("Explain moving avg", "Explain moving average"),
    ("Explain bullish", "Explain bullish"),
    ("Explain volatility", "Explain volatility"),
    ("Explain P/E", "Explain P/E ratio"),
    ("Explain forecast", "Explain forecast"),
]


EXPLAIN_TEMPLATE = (
    'Explain "{term}" to a complete beginner. Give: a one-sentence plain definition, '
    "one everyday analogy, how to read it in practice, and (if my current analysis is "
    "available) what it means for the numbers on my screen. Keep it under 150 words."
)
EXPLAIN_SIMPLE_TEMPLATE = (
    'Explain "{term}" like I\'m 10 years old. Two or three short sentences and one '
    "fun everyday comparison. No jargon."
)

_EXPLAIN_RE = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+)?(?:explain|define|describe|tell me about|break down)\s+"
    r"(?:to me\s+)?(?:what\s+)?(?:the\s+|a\s+|an\s+)?(.+?)\s*[?.!]*\s*$",
    re.IGNORECASE,
)
_SIMPLE_RE = re.compile(
    r"\b(?:like i'?m (?:10|ten|5|five|a (?:kid|child|beginner))|eli5|in simple terms|simply|"
    r"in plain english|for dummies|super simple|simpler)\b",
    re.IGNORECASE,
)


def parse_explain(message):
    """If the message is an 'explain <term>' prompt, return (term, simple_flag), else None."""
    m = _EXPLAIN_RE.match(message)
    if not m:
        return None
    term = m.group(1)
    simple = bool(_SIMPLE_RE.search(term))
    term = _SIMPLE_RE.sub("", term)
    term = re.sub(r"\b(?:to me|please|for me|is)\b", "", term, flags=re.IGNORECASE)
    term = re.sub(r"\s+", " ", term).strip(" ,.-?!\"'")
    if not term:
        return None
    return term, simple


def find_term(text):
    """Return the glossary key matching text, or None."""
    t = text.lower()
    for k, g in GLOSSARY.items():
        if t == k or t == g["name"].lower() or any(_has(t, a) for a in g["aliases"]):
            return k
    return None


def term_list():
    return ", ".join(g["name"] for g in GLOSSARY.values())


def _load_key():
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key:
        return key.strip()
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "api_key.txt")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    return None


def _has(text, alias):
    return re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text) is not None


class StockHawkBot:
    def __init__(self):
        self.context = ""
        self.result = None
        self.history = []
        key = _load_key()
        self.client = None
        if anthropic is not None and key:
            self.client = anthropic.Anthropic(api_key=key)

    @property
    def mode(self):
        return "Claude" if self.client else "Basic"

    # ----- context from the app -----
    def set_context(self, text):
        self.context = text

    def set_result(self, result):
        """Optional: pass the analysis dict so Basic mode can personalize answers."""
        self.result = result

    # ----- main entry -----
    def ask(self, message):
        low = message.lower().strip(" ?!.")
        if low in ("terms", "glossary", "list terms", "what terms do you know", "help"):
            return "Terms I can explain: " + term_list() + ".\n\nTry: explain RSI, explain P/E ratio, or explain volatility like I'm 10."

        parsed = parse_explain(message)
        if parsed:
            term, simple = parsed
            if self.client:
                tpl = EXPLAIN_SIMPLE_TEMPLATE if simple else EXPLAIN_TEMPLATE
                try:
                    return self._ask_claude(tpl.format(term=term))
                except Exception as e:
                    return f"(AI error: {e})\n\n" + self._explain_term(term, simple)
            return self._explain_term(term, simple)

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
        msgs = self.history[-12:]
        while msgs and msgs[0]["role"] != "user":
            msgs = msgs[1:]
        try:
            resp = self.client.messages.create(
                model=MODEL, max_tokens=700, system=system, messages=msgs
            )
        except Exception:
            self.history.pop()  # don't leave an unanswered message behind
            raise
        reply = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        self.history.append({"role": "assistant", "content": reply})
        return reply

    # ----- Basic mode -----
    def _basic(self, message):
        m = message.lower()

        if re.match(r"^\s*(hi|hello|hey|yo|sup)\b", m) or "what can you do" in m:
            return self._intro()

        if any(w in m for w in ("should i buy", "should i sell", "should i invest",
                                "buy or sell", "good investment", "is it a buy")):
            return ("I can't tell you what to buy or sell. StockHawk only draws a simple trend "
                    "line from past prices. If you're deciding on real money, do your own "
                    "research and consider talking to a licensed financial advisor.")

        if any(w in m for w in ("accurate", "accuracy", "reliable", "trust")):
            return ("Honest answer: not very. The forecast just extends a recent trend, and real "
                    "prices are moved by news, earnings and surprises that a straight line can't "
                    "see. It's great for learning how indicators work, not for betting money.")

        keys = [k for k, g in GLOSSARY.items() if any(_has(m, a) for a in g["aliases"])]
        if keys:
            return "\n\n----------\n\n".join(self._explain(k) for k in keys[:2])

        if any(w in m for w in ("outlook", "summary", "analysis", "what do the numbers", "what am i looking at")):
            return self._plain_summary()

        return ("I can explain terms in plain English. Try asking about: RSI, moving averages, "
                "bullish vs bearish, volatility, P/E ratio, market cap, dividends, ETFs, or "
                "\"how does the forecast work?\". You can also ask \"what does my analysis mean?\"")

    def _explain_term(self, term, simple=False):
        key = find_term(term)
        if key is None:
            return (f'I don\'t have "{term}" in my built-in glossary yet.\n\n'
                    f"Terms I can explain: {term_list()}.\n\n"
                    "With an Anthropic API key added, I can explain almost any term.")
        if simple:
            g = GLOSSARY[key]
            return f"{g['name']}\n\n{g['simple']}\n\nIn everyday terms: {g['analogy']}"
        return self._explain(key)

    def _intro(self):
        text = ("Hi! I'm StockHawk. I explain stock terms in plain English, no experience needed.\n\n"
                "Try asking: \"What is RSI?\", \"What's a moving average?\", or "
                "\"What does bullish mean?\"")
        if self.result:
            text += "\n\nYou can also ask \"what does my analysis mean?\" and I'll walk through the numbers on screen."
        return text

    def _explain(self, key):
        g = GLOSSARY[key]
        parts = [g["name"], g["simple"], "In everyday terms: " + g["analogy"], g["read"]]
        note = self._live_note(key)
        if note:
            parts.append(note)
        parts.append("Keep in mind: " + g["caveat"])
        return "\n\n".join(parts)

    def _live_note(self, key):
        r = self.result
        if not r:
            return ""
        t = r["ticker"]
        if key == "rsi" and r.get("rsi") is not None:
            v = r["rsi"]
            zone = "hot (overbought) zone" if v > 70 else "cold (oversold) zone" if v < 30 else "normal middle zone"
            return f"On your chart: {t}'s RSI is {v:.0f}, which is in the {zone}."
        if key == "sma" and r.get("sma20_last") is not None and r.get("sma50_last") is not None:
            a, b = r["sma20_last"], r["sma50_last"]
            rel = ("above, so recent prices are stronger than the longer-term average"
                   if a > b else "below, so recent prices are weaker than the longer-term average")
            return f"On your chart: {t}'s 20-day average is ${a:.2f} and the 50-day is ${b:.2f}. The short one is {rel}."
        if key == "trend":
            s = r["slope_per_day"]
            way = "up" if s > 0 else "down"
            return f"On your chart: {t}'s trend line is drifting {way} about ${abs(s):.2f} per day."
        if key == "bull_bear":
            return f"On your chart: StockHawk currently rates {t} as {r['outlook']}."
        if key == "forecast":
            n = len(r["forecast_prices"])
            chg = (r["forecast_prices"][-1] / r["last_price"] - 1) * 100
            return (f"On your chart: the dotted line has {t} moving {chg:+.1f}% over the next "
                    f"{n} trading days if the recent trend simply continues.")
        return ""

    def _plain_summary(self):
        r = self.result
        if not r:
            return "Analyze a ticker first (use the sidebar), then ask me what the numbers mean."
        lines = [f"Here's {r['ticker']} in plain English:",
                 f"The last price was ${r['last_price']:.2f}. StockHawk's overall read is {r['outlook']}."]
        if r["slope_per_day"] > 0:
            lines.append("The recent trend has been drifting upward.")
        else:
            lines.append("The recent trend has been drifting downward.")
        if r.get("rsi") is not None:
            v = r["rsi"]
            if v > 70:
                lines.append(f"RSI is {v:.0f}, which is high: the price rose fast and could cool off.")
            elif v < 30:
                lines.append(f"RSI is {v:.0f}, which is low: the price fell fast and could bounce.")
            else:
                lines.append(f"RSI is {v:.0f}, which is in the normal middle zone.")
        lines.append("Remember, this only extends recent trends. It can't see news or surprises.")
        return "\n\n".join(lines)
