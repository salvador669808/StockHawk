"""StockHawk - Streamlit version (dark, colorful theme).

Run locally:  streamlit run app.py
Not financial advice.
"""

import matplotlib.pyplot as plt
import streamlit as st

import predictor
from chatbot import StockHawkBot, QUICK_QUESTIONS

st.set_page_config(page_title="StockHawk", page_icon="🦅", layout="wide")

# ---------------------------------------------------------------- palette
BG = "#0B1020"
CARD = "#141B34"
TEXT = "#E8ECF8"
MUTED = "#8B95B8"
CYAN = "#22D3EE"
PURPLE = "#A78BFA"
PINK = "#F472B6"
GREEN = "#34D399"
RED = "#FB7185"
AMBER = "#FBBF24"

# ---------------------------------------------------------------- styling
st.markdown(
    f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&display=swap');

html, body, [class*="css"], .stApp {{
    font-family: 'Inter', sans-serif;
    color: {TEXT};
}}
.stApp {{
    background: radial-gradient(1200px 600px at 10% -10%, #1b1f4b 0%, transparent 60%),
                radial-gradient(900px 500px at 100% 0%, #3a1a4f 0%, transparent 55%),
                {BG};
}}
h1, h2, h3, h4 {{ font-family: 'Space Grotesk', sans-serif !important; letter-spacing: -0.01em; }}
header[data-testid="stHeader"] {{ background: transparent; }}
section[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #121836 0%, #0d1229 100%);
    border-right: 1px solid #232b52;
}}
.hero {{
    padding: 6px 0 2px 0;
}}
.hero h1 {{
    font-size: 2.6rem; margin: 0;
    background: linear-gradient(90deg, {CYAN}, {PURPLE}, {PINK});
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}}
.hero p {{ color: {MUTED}; margin: 2px 0 0 0; }}
.card {{
    background: {CARD};
    border: 1px solid #252e5a;
    border-radius: 16px;
    padding: 16px 18px;
    box-shadow: 0 8px 24px rgba(0,0,0,.25);
}}
.card .label {{ color: {MUTED}; font-size: .78rem; text-transform: uppercase; letter-spacing: .08em; }}
.card .value {{ font-family: 'Space Grotesk', sans-serif; font-size: 1.9rem; font-weight: 700; }}
.card .sub {{ color: {MUTED}; font-size: .8rem; }}
.pill {{
    display:inline-block; padding: 3px 12px; border-radius: 999px;
    font-weight: 600; font-size: .95rem;
}}
.stButton > button {{
    border-radius: 12px; border: 1px solid #2f3a73; background: #1a2246; color: {TEXT};
    transition: all .15s ease;
}}
.stButton > button:hover {{
    border-color: {CYAN}; color: {CYAN}; transform: translateY(-1px);
}}
.stButton > button[kind="primary"] {{
    background: linear-gradient(90deg, {CYAN}, {PURPLE});
    border: none; color: #0B1020; font-weight: 700;
}}
.stButton > button[kind="primary"]:hover {{ color: #0B1020; filter: brightness(1.1); }}
div[data-testid="stChatMessage"] {{
    background: {CARD}; border: 1px solid #252e5a; border-radius: 14px;
}}
div[data-testid="stExpander"] {{
    background: {CARD}; border: 1px solid #252e5a; border-radius: 14px;
}}
.disclaimer {{ color: {MUTED}; font-size: .8rem; text-align:center; padding: 14px 0 4px; }}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- state
if "bot" not in st.session_state:
    st.session_state.bot = StockHawkBot()
    st.session_state.messages = [
        {"role": "assistant",
         "content": "Hi, I'm StockHawk 🦅 New to stocks? Ask me about any term, like RSI, "
                    "and I'll explain it in plain English. Tap a button below to start."}
    ]
    st.session_state.result = None
bot = st.session_state.bot


@st.cache_data(ttl=600, show_spinner=False)
def run_analysis(ticker, period, horizon):
    return predictor.analyze(ticker, period, horizon)


def card(label, value, sub="", color=TEXT):
    return (f'<div class="card"><div class="label">{label}</div>'
            f'<div class="value" style="color:{color}">{value}</div>'
            f'<div class="sub">{sub}</div></div>')


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### 🦅 StockHawk")
    ticker = st.text_input("Ticker symbol", value="AAPL", help="e.g. AAPL, TSLA, MSFT")
    period = st.selectbox("History", ["3mo", "6mo", "1y", "2y", "5y"], index=2)
    horizon = st.slider("Forecast days", 1, 30, 5)
    go = st.button("Analyze", type="primary", use_container_width=True)
    st.caption(f"Chatbot mode: **{bot.mode}**")

if go:
    try:
        with st.spinner("Loading data..."):
            res = run_analysis(ticker, period, horizon)
        st.session_state.result = res
        bot.set_context(predictor.summary_text(res))
        bot.set_result(res)
    except Exception as e:
        st.session_state.result = None
        st.error(str(e))

# ---------------------------------------------------------------- header
st.markdown(
    '<div class="hero"><h1>StockHawk</h1>'
    '<p>Spot the trend. Learn the terms. Not financial advice.</p></div>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- results
r = st.session_state.result
if r:
    outlook_color = {"Bullish": GREEN, "Bearish": RED}.get(r["outlook"], AMBER)
    rsi = r["rsi"]
    if rsi is None:
        rsi_txt, rsi_sub, rsi_col = "n/a", "", TEXT
    else:
        rsi_txt = f"{rsi:.0f}"
        rsi_sub = "overbought" if rsi > 70 else "oversold" if rsi < 30 else "normal range"
        rsi_col = RED if rsi > 70 else GREEN if rsi < 30 else TEXT
    chg = (r["forecast_prices"][-1] / r["last_price"] - 1) * 100

    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(card(f"{r['ticker']} last close", f"${r['last_price']:.2f}"), unsafe_allow_html=True)
    c2.markdown(card("Outlook", r["outlook"], f"score {r['score']}", outlook_color), unsafe_allow_html=True)
    c3.markdown(card("RSI (14)", rsi_txt, rsi_sub, rsi_col), unsafe_allow_html=True)
    c4.markdown(card(f"{len(r['forecast_prices'])}-day forecast", f"{chg:+.1f}%",
                     "if the trend continues", GREEN if chg >= 0 else RED), unsafe_allow_html=True)

    st.write("")
    df = r["history"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    fig.patch.set_facecolor(CARD)
    ax.set_facecolor(CARD)
    ax.plot(df.index, df["Close"], color=CYAN, linewidth=2, label="Price")
    ax.fill_between(df.index, df["Close"], df["Close"].min(), color=CYAN, alpha=0.08)
    ax.plot(df.index, r["sma20"], color=AMBER, linewidth=1.3, label="20-day avg")
    ax.plot(df.index, r["sma50"], color=PURPLE, linewidth=1.3, label="50-day avg")
    fx = [df.index[-1]] + r["forecast_dates"]
    fy = [r["last_price"]] + r["forecast_prices"]
    ax.plot(fx, fy, "--", marker="o", color=PINK, linewidth=2, label="Forecast")
    ax.grid(color="#252e5a", alpha=0.6, linewidth=0.6)
    ax.tick_params(colors=MUTED)
    for s in ax.spines.values():
        s.set_visible(False)
    leg = ax.legend(facecolor=CARD, edgecolor="#252e5a", labelcolor=TEXT, loc="upper left")
    fig.autofmt_xdate()
    fig.tight_layout()
    st.pyplot(fig)

    with st.expander("Full analysis"):
        st.text(predictor.summary_text(r))
else:
    st.info("👈 Pick a ticker in the sidebar and click Analyze.")

# ---------------------------------------------------------------- chat
st.markdown("### Ask StockHawk")
st.caption("Beginner-friendly answers. Try a quick question:")

clicked = None
cols = st.columns(len(QUICK_QUESTIONS))
for col, (label, q) in zip(cols, QUICK_QUESTIONS):
    if col.button(label, key=f"q_{label}", use_container_width=True):
        clicked = q

prompt = st.chat_input("Ask anything, like “explain RSI like I'm 10”")
prompt = prompt or clicked

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.spinner("Thinking..."):
        reply = bot.ask(prompt)
    st.session_state.messages.append({"role": "assistant", "content": reply})

for m in st.session_state.messages:
    with st.chat_message(m["role"], avatar="🦅" if m["role"] == "assistant" else None):
        st.markdown(m["content"])

st.markdown(
    '<div class="disclaimer">StockHawk is a learning project. Forecasts are simple trend '
    'lines and cannot reliably predict markets. Not financial advice.</div>',
    unsafe_allow_html=True,
)
