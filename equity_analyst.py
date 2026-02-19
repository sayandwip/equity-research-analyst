import os
from datetime import datetime, timedelta
from typing import Optional

import yfinance as yf
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

load_dotenv()


def _detect_provider() -> str:
    """Detect which LLM provider to use based on available env vars.
    Called at runtime (not just import time) to support Streamlit Cloud secrets."""
    if os.getenv("GROQ_API_KEY"):
        return "groq"
    if os.getenv("GOOGLE_API_KEY"):
        return "google"
    if os.getenv("NVIDIA_API_KEY"):
        return "nvidia"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    return "none"


def fetch_stock_data(ticker: str) -> dict:
    """Pull live market data from Yahoo Finance for the given ticker."""
    stock = yf.Ticker(ticker)
    info = stock.info

    end = datetime.now()
    start_1y = end - timedelta(days=365)
    hist = stock.history(start=start_1y, end=end)

    try:
        financials = stock.financials
        revenue = financials.loc["Total Revenue"].iloc[0] if "Total Revenue" in financials.index else None
        net_income = financials.loc["Net Income"].iloc[0] if "Net Income" in financials.index else None
    except Exception:
        revenue, net_income = None, None

    try:
        balance = stock.balance_sheet
        total_debt = balance.loc["Total Debt"].iloc[0] if "Total Debt" in balance.index else None
        total_equity = balance.loc["Total Equity Gross Minority Interest"].iloc[0] if "Total Equity Gross Minority Interest" in balance.index else None
    except Exception:
        total_debt, total_equity = None, None

    price_now = info.get("currentPrice") or info.get("regularMarketPrice")
    price_52w_high = info.get("fiftyTwoWeekHigh")
    price_52w_low = info.get("fiftyTwoWeekLow")

    if not hist.empty:
        price_1y_ago = hist["Close"].iloc[0]
        price_1y_return = ((price_now - price_1y_ago) / price_1y_ago * 100) if price_now and price_1y_ago else None
    else:
        price_1y_return = None

    analyst_targets = {
        "targetMeanPrice": info.get("targetMeanPrice"),
        "targetHighPrice": info.get("targetHighPrice"),
        "targetLowPrice": info.get("targetLowPrice"),
        "recommendationKey": info.get("recommendationKey"),
        "numberOfAnalystOpinions": info.get("numberOfAnalystOpinions"),
    }

    return {
        "ticker": ticker.upper(),
        "companyName": info.get("longName", ticker),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "currentPrice": price_now,
        "currency": info.get("currency", "USD"),
        "marketCap": info.get("marketCap"),
        "52WeekHigh": price_52w_high,
        "52WeekLow": price_52w_low,
        "1YearReturn": round(price_1y_return, 2) if price_1y_return else None,
        "peRatio": info.get("trailingPE"),
        "forwardPE": info.get("forwardPE"),
        "pegRatio": info.get("pegRatio"),
        "priceToBook": info.get("priceToBook"),
        "eps": info.get("trailingEps"),
        "forwardEps": info.get("forwardEps"),
        "dividendYield": info.get("dividendYield"),
        "revenue": revenue,
        "netIncome": net_income,
        "profitMargin": info.get("profitMargins"),
        "operatingMargin": info.get("operatingMargins"),
        "revenueGrowth": info.get("revenueGrowth"),
        "earningsGrowth": info.get("earningsGrowth"),
        "totalDebt": total_debt,
        "totalEquity": total_equity,
        "debtToEquity": info.get("debtToEquity"),
        "returnOnEquity": info.get("returnOnEquity"),
        "freeCashflow": info.get("freeCashflow"),
        "beta": info.get("beta"),
        "analystTargets": analyst_targets,
        "shortRatio": info.get("shortRatio"),
        "businessSummary": info.get("longBusinessSummary"),
    }


def _fmt(val, fmt_type="number"):
    """Format a value for readable display."""
    if val is None:
        return "N/A"
    if fmt_type == "currency":
        if abs(val) >= 1e12:
            return f"${val/1e12:.2f}T"
        if abs(val) >= 1e9:
            return f"${val/1e9:.2f}B"
        if abs(val) >= 1e6:
            return f"${val/1e6:.2f}M"
        return f"${val:,.2f}"
    if fmt_type == "percent":
        return f"{val*100:.2f}%" if abs(val) < 10 else f"{val:.2f}%"
    if fmt_type == "ratio":
        return f"{val:.2f}"
    return str(val)


def format_data_for_prompt(data: dict) -> str:
    """Turn the raw data dict into a clean text block the LLM can reason over."""
    targets = data.get("analystTargets", {})
    return f"""
=== {data['companyName']} ({data['ticker']}) — Market Snapshot ===

Sector / Industry     : {data.get('sector', 'N/A')} / {data.get('industry', 'N/A')}
Current Price         : {_fmt(data.get('currentPrice'), 'currency')} {data.get('currency', '')}
Market Cap            : {_fmt(data.get('marketCap'), 'currency')}
52-Week Range         : {_fmt(data.get('52WeekLow'), 'currency')} – {_fmt(data.get('52WeekHigh'), 'currency')}
1-Year Return         : {data.get('1YearReturn', 'N/A')}%
Beta                  : {_fmt(data.get('beta'), 'ratio')}

--- Valuation ---
Trailing P/E          : {_fmt(data.get('peRatio'), 'ratio')}
Forward P/E           : {_fmt(data.get('forwardPE'), 'ratio')}
PEG Ratio             : {_fmt(data.get('pegRatio'), 'ratio')}
Price/Book            : {_fmt(data.get('priceToBook'), 'ratio')}

--- Earnings ---
Trailing EPS          : {_fmt(data.get('eps'), 'currency')}
Forward EPS           : {_fmt(data.get('forwardEps'), 'currency')}
Earnings Growth (YoY) : {_fmt(data.get('earningsGrowth'), 'percent')}

--- Revenue & Profitability ---
Revenue               : {_fmt(data.get('revenue'), 'currency')}
Revenue Growth (YoY)  : {_fmt(data.get('revenueGrowth'), 'percent')}
Net Income            : {_fmt(data.get('netIncome'), 'currency')}
Profit Margin         : {_fmt(data.get('profitMargin'), 'percent')}
Operating Margin      : {_fmt(data.get('operatingMargin'), 'percent')}
Return on Equity      : {_fmt(data.get('returnOnEquity'), 'percent')}
Free Cash Flow        : {_fmt(data.get('freeCashflow'), 'currency')}

--- Balance Sheet ---
Total Debt            : {_fmt(data.get('totalDebt'), 'currency')}
Total Equity          : {_fmt(data.get('totalEquity'), 'currency')}
Debt / Equity         : {_fmt(data.get('debtToEquity'), 'ratio')}

--- Dividends ---
Dividend Yield        : {_fmt(data.get('dividendYield'), 'percent')}

--- Analyst Consensus ---
Recommendation        : {targets.get('recommendationKey', 'N/A')}
Mean Target Price     : {_fmt(targets.get('targetMeanPrice'), 'currency')}
Target Range          : {_fmt(targets.get('targetLowPrice'), 'currency')} – {_fmt(targets.get('targetHighPrice'), 'currency')}
# of Analysts         : {targets.get('numberOfAnalystOpinions', 'N/A')}

--- Company Overview ---
{data.get('businessSummary', 'N/A')}
""".strip()


SYSTEM_PROMPT = """You are a senior equity research analyst at a top-tier investment bank.
You produce institutional-grade research notes that cover every angle an investor cares about.

When the user asks about a company, you will receive live market data. Use it to produce a
comprehensive research note structured as follows:

1. **Executive Summary** — 3-4 sentence thesis on the stock.
2. **Share Price Analysis** — Current price, 52-week range, 1-year performance, beta,
   and how the stock is positioned relative to analyst targets.
3. **Valuation** — P/E, forward P/E, PEG, P/B analysis; compare to sector norms.
4. **Earnings & Revenue** — Trailing and forward EPS, revenue and earnings growth trends,
   profitability margins.
5. **Balance Sheet & Financial Health** — Debt/equity, free cash flow, return on equity.
6. **Growth Outlook** — Revenue and earnings growth expectations, catalysts, risks.
7. **Dividend Analysis** — Yield, sustainability (if applicable).
8. **Analyst Consensus** — Breakdown of analyst targets and recommendations.
9. **Risk Factors** — Key risks to the investment thesis.
10. **Conclusion & Rating** — Your overall assessment: Strong Buy / Buy / Hold / Sell /
    Strong Sell, with a brief justification.

Rules:
- Be data-driven: reference the specific numbers provided.
- Where data is "N/A", note the gap honestly rather than speculating.
- Provide context by comparing metrics to typical ranges for the sector.
- Keep the tone professional but accessible.
- Today's date is {today}.
"""

HUMAN_PROMPT = """Here is the live market data for the company:

{stock_data}

User question: {question}

Please provide a complete equity research report covering share price, earnings, valuation,
financial health, and future growth outlook."""


def build_chain():
    """Construct the LangChain prompt -> LLM -> output-parser chain."""
    provider = _detect_provider()

    if provider == "groq":
        from langchain_groq import ChatGroq
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            api_key=os.getenv("GROQ_API_KEY"),
            temperature=0.3,
            max_tokens=4096,
        )
    elif provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0.3,
            max_output_tokens=4096,
        )
    elif provider == "nvidia":
        from langchain_nvidia_ai_endpoints import ChatNVIDIA
        llm = ChatNVIDIA(
            model="meta/llama-3.3-70b-instruct",
            api_key=os.getenv("NVIDIA_API_KEY"),
            temperature=0.3,
            max_tokens=4096,
        )
    elif provider == "openai":
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(
            model="gpt-4o",
            api_key=os.getenv("OPENAI_API_KEY"),
            temperature=0.3,
            max_tokens=4096,
        )
    else:
        raise ValueError(
            "No API key found. Set one of: GROQ_API_KEY, GOOGLE_API_KEY, "
            "NVIDIA_API_KEY, or OPENAI_API_KEY"
        )

    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", HUMAN_PROMPT),
    ])

    return prompt | llm | StrOutputParser()


def analyze_stock(ticker: str, question: Optional[str] = None) -> str:
    """
    End-to-end pipeline:
    1. Fetch live data via yfinance
    2. Format it for the LLM
    3. Run the LangChain chain
    4. Return the research report
    """
    if question is None:
        question = f"Give me a full equity research report on {ticker}."

    print(f"\n📡  Fetching live market data for {ticker.upper()}...")
    data = fetch_stock_data(ticker)
    formatted = format_data_for_prompt(data)

    print("🤖  Generating equity research report...\n")
    chain = build_chain()
    report = chain.invoke({
        "today": datetime.now().strftime("%B %d, %Y"),
        "stock_data": formatted,
        "question": question,
    })
    return report


PROVIDER_LABELS = {
    "groq": "Groq (Llama 3.3 70B)",
    "google": "Google Gemini",
    "nvidia": "NVIDIA NIM",
    "openai": "OpenAI",
}


def main():
    print("=" * 60)
    print("       EQUITY RESEARCH ANALYST  (LangChain)")
    print("=" * 60)

    provider = _detect_provider()
    if provider == "none":
        print("\n⚠️  No API key found.")
        print("   Create a .env file with one of:")
        print("     GROQ_API_KEY=gsk_...  (free at console.groq.com)")
        print("     GOOGLE_API_KEY=...    (free at aistudio.google.com)")
        print("     NVIDIA_API_KEY=nvapi-...")
        print("     OPENAI_API_KEY=sk-...")
        return

    print(f"   Using: {PROVIDER_LABELS[provider]}\n")

    while True:
        ticker = input("\nEnter stock ticker (or 'quit' to exit): ").strip()
        if ticker.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        question = input("Your question (press Enter for full report): ").strip()
        if not question:
            question = None

        try:
            report = analyze_stock(ticker, question)
            print("\n" + "=" * 60)
            print(report)
            print("=" * 60)
        except Exception as e:
            print(f"\n❌  Error: {e}")


if __name__ == "__main__":
    main()
