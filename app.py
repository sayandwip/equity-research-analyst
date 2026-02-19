import os
import streamlit as st

# Inject Streamlit Cloud secrets into env vars so equity_analyst.py can read them
for key in ("GROQ_API_KEY", "GOOGLE_API_KEY", "NVIDIA_API_KEY", "OPENAI_API_KEY"):
    try:
        val = st.secrets.get(key)
        if val:
            os.environ[key] = val
    except Exception:
        pass

import yfinance as yf
from datetime import datetime
from equity_analyst import (
    fetch_stock_data,
    format_data_for_prompt,
    build_chain,
    _fmt,
    _detect_provider,
    PROVIDER_LABELS,
)


# ── Popular stocks for quick lookup & autocomplete ───────────────────────────
POPULAR_STOCKS = {
    "apple": "AAPL", "microsoft": "MSFT", "google": "GOOGL", "alphabet": "GOOGL",
    "amazon": "AMZN", "tesla": "TSLA", "nvidia": "NVDA", "meta": "META",
    "facebook": "META", "netflix": "NFLX", "amd": "AMD",
    "intel": "INTC", "ibm": "IBM", "oracle": "ORCL", "salesforce": "CRM",
    "adobe": "ADBE", "paypal": "PYPL", "uber": "UBER", "airbnb": "ABNB",
    "spotify": "SPOT", "snap": "SNAP", "pinterest": "PINS", "twitter": "TWTR",
    "disney": "DIS", "walmart": "WMT", "costco": "COST", "target": "TGT",
    "nike": "NKE", "starbucks": "SBUX", "mcdonalds": "MCD", "coca cola": "KO",
    "pepsi": "PEP", "pepsico": "PEP", "johnson & johnson": "JNJ",
    "procter & gamble": "PG", "pfizer": "PFE", "moderna": "MRNA",
    "jpmorgan": "JPM", "jp morgan": "JPM", "goldman sachs": "GS",
    "bank of america": "BAC", "morgan stanley": "MS", "visa": "V",
    "mastercard": "MA", "berkshire hathaway": "BRK-B", "boeing": "BA",
    "lockheed martin": "LMT", "general electric": "GE", "ford": "F",
    "general motors": "GM", "toyota": "TM", "sony": "SONY", "samsung": "005930.KS",
    "alibaba": "BABA", "tencent": "TCEHY", "baidu": "BIDU",
    "reliance": "RELIANCE.NS", "reliance industries": "RELIANCE.NS",
    "tata": "TCS.NS", "tcs": "TCS.NS", "tata consultancy": "TCS.NS",
    "infosys": "INFY", "wipro": "WIT", "hdfc bank": "HDFCBANK.NS",
    "hdfc": "HDFCBANK.NS", "icici bank": "ICICIBANK.NS", "icici": "ICICIBANK.NS",
    "sbi": "SBIN.NS", "state bank of india": "SBIN.NS",
    "bharti airtel": "BHARTIARTL.NS", "airtel": "BHARTIARTL.NS",
    "asian paints": "ASIANPAINT.NS", "maruti": "MARUTI.NS",
    "maruti suzuki": "MARUTI.NS", "itc": "ITC.NS",
    "exxon": "XOM", "exxon mobil": "XOM", "chevron": "CVX",
    "coinbase": "COIN", "palantir": "PLTR", "snowflake": "SNOW",
    "shopify": "SHOP", "zoom": "ZM", "crowdstrike": "CRWD",
    "broadcom": "AVGO", "qualcomm": "QCOM", "micron": "MU",
    "arm": "ARM", "super micro": "SMCI", "supermicro": "SMCI",
}


def resolve_to_ticker(user_input: str) -> tuple:
    """
    Resolve user input (ticker or company name) to a valid Yahoo Finance ticker.
    Returns (ticker, matched_name_or_None).
    """
    cleaned = user_input.strip()
    if not cleaned:
        return ("", None)

    # 1) Check popular stocks lookup (case-insensitive)
    lower = cleaned.lower()
    if lower in POPULAR_STOCKS:
        return (POPULAR_STOCKS[lower], lower.title())

    # Partial match: check if input is contained in any known name
    for name, symbol in POPULAR_STOCKS.items():
        if lower in name:
            return (symbol, name.title())

    # 2) If it looks like a ticker already (short, alphanumeric), try it directly
    if len(cleaned) <= 12 and cleaned.replace(".", "").replace("-", "").isalnum():
        return (cleaned.upper(), None)

    # 3) Use yfinance search as a fallback for unknown names
    try:
        results = yf.Search(cleaned, max_results=5)
        if results.quotes:
            best = results.quotes[0]
            return (best["symbol"], best.get("shortname", best.get("longname", "")))
    except Exception:
        pass

    # 4) Last resort: treat it as a ticker
    return (cleaned.upper(), None)

# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Equity Research Analyst",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    * { font-family: 'Inter', sans-serif; }

    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1100px;
    }

    /* Header bar */
    .header-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.8rem 0;
        border-bottom: 1px solid #e0e0e0;
        margin-bottom: 1.5rem;
    }
    .header-title {
        font-size: 1.6rem;
        font-weight: 700;
        color: #1a1a2e;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .header-user {
        display: flex;
        align-items: center;
        gap: 0.6rem;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 0.4rem 1rem 0.4rem 0.5rem;
        border-radius: 24px;
        color: white;
        font-weight: 500;
        font-size: 0.85rem;
    }
    .avatar {
        width: 32px;
        height: 32px;
        background: rgba(255,255,255,0.3);
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.9rem;
    }

    /* Search area */
    .search-container {
        background: linear-gradient(135deg, #f5f7fa 0%, #e8ecf1 100%);
        border-radius: 16px;
        padding: 2.5rem 2rem;
        text-align: center;
        margin-bottom: 1.5rem;
        border: 1px solid #e0e0e0;
    }
    .search-title {
        font-size: 1.5rem;
        font-weight: 600;
        color: #1a1a2e;
        margin-bottom: 0.3rem;
    }
    .search-subtitle {
        color: #6b7280;
        font-size: 0.9rem;
        margin-bottom: 1.5rem;
    }

    /* Metric cards */
    .metric-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 1rem;
        margin: 1.5rem 0;
    }
    .metric-card {
        background: white;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 1.2rem;
        text-align: center;
        transition: transform 0.2s, box-shadow 0.2s;
    }
    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
    }
    .metric-label {
        font-size: 0.75rem;
        color: #6b7280;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-bottom: 0.3rem;
    }
    .metric-value {
        font-size: 1.3rem;
        font-weight: 700;
        color: #1a1a2e;
    }
    .metric-value.green { color: #059669; }
    .metric-value.red { color: #dc2626; }

    /* Report section */
    .report-container {
        background: white;
        border: 1px solid #e5e7eb;
        border-radius: 16px;
        padding: 2rem;
        line-height: 1.7;
        font-size: 0.95rem;
        color: #374151;
    }
    .report-container h1, .report-container h2, .report-container h3 {
        color: #1a1a2e;
    }

    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background: #1a1a2e;
        color: white;
    }
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown li,
    section[data-testid="stSidebar"] .stMarkdown h1,
    section[data-testid="stSidebar"] .stMarkdown h2,
    section[data-testid="stSidebar"] .stMarkdown h3 {
        color: white !important;
    }

    .sidebar-logo {
        font-size: 1.3rem;
        font-weight: 700;
        color: white !important;
        padding: 0.5rem 0 1.5rem 0;
        border-bottom: 1px solid rgba(255,255,255,0.15);
        margin-bottom: 1rem;
    }

    .history-item {
        background: rgba(255,255,255,0.08);
        border-radius: 10px;
        padding: 0.7rem 0.9rem;
        margin-bottom: 0.5rem;
        cursor: pointer;
        transition: background 0.2s;
        border-left: 3px solid transparent;
    }
    .history-item:hover {
        background: rgba(255,255,255,0.15);
    }
    .history-item.active {
        border-left-color: #667eea;
        background: rgba(102,126,234,0.15);
    }
    .history-ticker {
        font-weight: 600;
        font-size: 0.95rem;
        color: white;
    }
    .history-time {
        font-size: 0.72rem;
        color: rgba(255,255,255,0.5);
        margin-top: 2px;
    }
    .history-section-title {
        font-size: 0.7rem;
        text-transform: uppercase;
        letter-spacing: 1px;
        color: rgba(255,255,255,0.4) !important;
        margin: 1.2rem 0 0.6rem 0;
        font-weight: 600;
    }

    /* Provider badge */
    .provider-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
        background: rgba(255,255,255,0.1);
        border-radius: 8px;
        padding: 0.3rem 0.7rem;
        font-size: 0.72rem;
        color: rgba(255,255,255,0.7);
        margin-top: 0.5rem;
    }

    /* Spinner */
    .stSpinner > div {
        border-top-color: #667eea !important;
    }

    /* Quick action chips */
    .chip-container {
        display: flex;
        gap: 0.5rem;
        justify-content: center;
        flex-wrap: wrap;
        margin-top: 1rem;
    }
    .chip {
        background: white;
        border: 1px solid #d1d5db;
        border-radius: 20px;
        padding: 0.4rem 1rem;
        font-size: 0.8rem;
        color: #4b5563;
        cursor: pointer;
        transition: all 0.2s;
    }
    .chip:hover {
        border-color: #667eea;
        color: #667eea;
        background: #f0f0ff;
    }
</style>
""", unsafe_allow_html=True)


# ── Session State ────────────────────────────────────────────────────────────
if "history" not in st.session_state:
    st.session_state.history = []
if "current_report" not in st.session_state:
    st.session_state.current_report = None
if "current_data" not in st.session_state:
    st.session_state.current_data = None
if "current_ticker" not in st.session_state:
    st.session_state.current_ticker = ""
if "user_name" not in st.session_state:
    st.session_state.user_name = "Analyst"


# ── Sidebar: History ────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="sidebar-logo">📊 EquityAI</div>', unsafe_allow_html=True)

    provider_label = PROVIDER_LABELS.get(_detect_provider(), "Unknown")
    st.markdown(f'<div class="provider-badge">⚡ {provider_label}</div>', unsafe_allow_html=True)

    st.markdown('<p class="history-section-title">Search History</p>', unsafe_allow_html=True)

    if st.session_state.history:
        for i, item in enumerate(reversed(st.session_state.history)):
            is_active = (st.session_state.current_ticker == item["ticker"])
            active_cls = "active" if is_active else ""
            st.markdown(f"""
                <div class="history-item {active_cls}">
                    <div class="history-ticker">{item["ticker"]} — {item["name"]}</div>
                    <div class="history-time">{item["time"]}</div>
                </div>
            """, unsafe_allow_html=True)

            if st.button(f"Load {item['ticker']}", key=f"hist_{i}", use_container_width=True):
                st.session_state.current_report = item["report"]
                st.session_state.current_data = item["data"]
                st.session_state.current_ticker = item["ticker"]
                st.rerun()
    else:
        st.markdown(
            '<p style="color:rgba(255,255,255,0.4); font-size:0.82rem; text-align:center; '
            'margin-top:1rem;">No searches yet.<br>Try analyzing a stock!</p>',
            unsafe_allow_html=True,
        )

    st.markdown("---")
    new_name = st.text_input("Your Name", value=st.session_state.user_name, label_visibility="collapsed",
                              placeholder="Enter your name")
    if new_name:
        st.session_state.user_name = new_name


# ── Header Bar ───────────────────────────────────────────────────────────────
initials = "".join([w[0].upper() for w in st.session_state.user_name.split()[:2]])
st.markdown(f"""
<div class="header-bar">
    <div class="header-title">📊 Equity Research Analyst</div>
    <div class="header-user">
        <div class="avatar">{initials}</div>
        {st.session_state.user_name}
    </div>
</div>
""", unsafe_allow_html=True)


# ── Search Section ───────────────────────────────────────────────────────────
st.markdown("""
<div class="search-container">
    <div class="search-title">Analyze Any Public Company</div>
    <div class="search-subtitle">Search by <b>stock ticker</b> or <b>company name</b> — we'll find it for you</div>
</div>
""", unsafe_allow_html=True)

col1, col2, col3 = st.columns([1, 3, 1])
with col2:
    search_col1, search_col2 = st.columns([4, 1])
    with search_col1:
        ticker_input = st.text_input(
            "Stock Ticker or Company Name",
            placeholder="e.g.  AAPL  ·  Apple  ·  Tesla  ·  Reliance  ·  NVDA",
            label_visibility="collapsed",
        )
    with search_col2:
        analyze_btn = st.button("🔍 Analyze", type="primary", use_container_width=True)

    question_input = st.text_input(
        "Question",
        placeholder="Ask a specific question or leave blank for full report...",
        label_visibility="collapsed",
    )

    st.markdown("""
    <div class="chip-container">
        <span class="chip">Apple</span>
        <span class="chip">Tesla</span>
        <span class="chip">Microsoft</span>
        <span class="chip">NVIDIA</span>
        <span class="chip">Google</span>
        <span class="chip">Amazon</span>
        <span class="chip">Reliance</span>
        <span class="chip">TCS</span>
    </div>
    """, unsafe_allow_html=True)


# ── Analysis Logic ───────────────────────────────────────────────────────────
if analyze_btn and ticker_input.strip():
    raw_input = ticker_input.strip()

    with st.spinner(f"Resolving \"{raw_input}\"..."):
        ticker, matched_name = resolve_to_ticker(raw_input)

    if not ticker:
        st.error("Please enter a stock ticker or company name.")
        st.stop()

    if matched_name:
        st.info(f"🔎 Matched **\"{raw_input}\"** → **{ticker}** ({matched_name})")

    question = question_input.strip() if question_input.strip() else f"Give me a full equity research report on {ticker}."

    with st.spinner(f"📡 Fetching live market data for {ticker}..."):
        try:
            data = fetch_stock_data(ticker)
        except Exception as e:
            st.error(f"Could not fetch data for **{ticker}**. Please check the ticker/company name. Error: {e}")
            st.stop()

    formatted = format_data_for_prompt(data)

    with st.spinner("🤖 Generating equity research report..."):
        try:
            chain = build_chain()
            report = chain.invoke({
                "today": datetime.now().strftime("%B %d, %Y"),
                "stock_data": formatted,
                "question": question,
            })
        except Exception as e:
            st.error(f"LLM error: {e}")
            st.stop()

    st.session_state.current_report = report
    st.session_state.current_data = data
    st.session_state.current_ticker = ticker

    st.session_state.history.append({
        "ticker": ticker,
        "name": data.get("companyName", ticker),
        "time": datetime.now().strftime("%b %d, %Y  %I:%M %p"),
        "report": report,
        "data": data,
    })
    st.rerun()


# ── Display Results ──────────────────────────────────────────────────────────
if st.session_state.current_data and st.session_state.current_report:
    data = st.session_state.current_data
    report = st.session_state.current_report

    st.markdown(f"### {data.get('companyName', '')} ({data.get('ticker', '')})")
    st.caption(f"{data.get('sector', '')} · {data.get('industry', '')} · {data.get('currency', 'USD')}")

    # Key metrics row
    price = data.get("currentPrice")
    year_return = data.get("1YearReturn")
    return_color = "green" if year_return and year_return > 0 else "red"
    pe = data.get("peRatio")
    mcap = data.get("marketCap")

    st.markdown(f"""
    <div class="metric-grid">
        <div class="metric-card">
            <div class="metric-label">Current Price</div>
            <div class="metric-value">{_fmt(price, 'currency')}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">1-Year Return</div>
            <div class="metric-value {return_color}">{year_return}%</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">P/E Ratio</div>
            <div class="metric-value">{_fmt(pe, 'ratio')}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Market Cap</div>
            <div class="metric-value">{_fmt(mcap, 'currency')}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Second row of metrics
    eps = data.get("eps")
    fwd_eps = data.get("forwardEps")
    rev_growth = data.get("revenueGrowth")
    fcf = data.get("freeCashflow")

    st.markdown(f"""
    <div class="metric-grid">
        <div class="metric-card">
            <div class="metric-label">EPS (Trailing)</div>
            <div class="metric-value">{_fmt(eps, 'currency')}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">EPS (Forward)</div>
            <div class="metric-value">{_fmt(fwd_eps, 'currency')}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Revenue Growth</div>
            <div class="metric-value green">{_fmt(rev_growth, 'percent')}</div>
        </div>
        <div class="metric-card">
            <div class="metric-label">Free Cash Flow</div>
            <div class="metric-value">{_fmt(fcf, 'currency')}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Analyst target bar
    targets = data.get("analystTargets", {})
    target_mean = targets.get("targetMeanPrice")
    rec = targets.get("recommendationKey", "N/A")
    num_analysts = targets.get("numberOfAnalystOpinions", "N/A")
    rec_color = "#059669" if rec in ("buy", "strongBuy", "strong_buy") else "#eab308" if rec == "hold" else "#dc2626"

    st.markdown(f"""
    <div style="display:flex; gap:1rem; margin:1rem 0 1.5rem 0; align-items:center;">
        <div style="background:{rec_color}; color:white; padding:0.4rem 1.2rem; border-radius:20px;
                    font-weight:600; font-size:0.85rem; text-transform:uppercase;">{rec}</div>
        <span style="color:#6b7280; font-size:0.85rem;">
            Target: <b>{_fmt(target_mean, 'currency')}</b> · {num_analysts} analysts
        </span>
    </div>
    """, unsafe_allow_html=True)

    # Full report
    st.markdown('<div class="report-container">', unsafe_allow_html=True)
    st.markdown(report)
    st.markdown('</div>', unsafe_allow_html=True)

    # Download button
    st.download_button(
        label="📥 Download Report as Text",
        data=report,
        file_name=f"{data.get('ticker', 'report')}_equity_research_{datetime.now().strftime('%Y%m%d')}.txt",
        mime="text/plain",
    )
