# Equity Research Analyst Tool

An AI-powered equity research tool built with **LangChain** and **OpenAI** that generates institutional-grade research reports for any publicly traded stock.

## What It Does

Enter a stock ticker and the tool will:

1. **Fetch live market data** — price, valuation ratios, earnings, revenue, balance sheet, analyst targets — via Yahoo Finance.
2. **Generate a full research report** — using GPT-4o through LangChain, covering:
   - Share price analysis
   - Valuation (P/E, PEG, P/B)
   - Earnings & revenue trends
   - Balance sheet health
   - Growth outlook & catalysts
   - Dividend analysis
   - Analyst consensus
   - Risk factors
   - Overall rating (Strong Buy → Strong Sell)

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure your OpenAI API key

Copy the example env file and add your key:

```bash
cp .env.example .env
```

Edit `.env` and replace the placeholder with your actual key:

```
OPENAI_API_KEY=sk-your-actual-key
```

### 3. Run the tool

```bash
python equity_analyst.py
```

## Usage

```
============================================================
       EQUITY RESEARCH ANALYST  (LangChain + OpenAI)
============================================================

Enter stock ticker (or 'quit' to exit): AAPL
Your question (press Enter for full report):
```

You can also ask specific questions:

```
Enter stock ticker (or 'quit' to exit): TSLA
Your question (press Enter for full report): Is Tesla overvalued right now?
```

## Use as a Python Module

```python
from equity_analyst import analyze_stock

report = analyze_stock("MSFT")
print(report)

report = analyze_stock("NVDA", question="What are the biggest risks for NVIDIA?")
print(report)
```

## Project Structure

```
├── equity_analyst.py   # Main application
├── requirements.txt    # Python dependencies
├── .env.example        # Template for API key
└── README.md
```
