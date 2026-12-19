# Stock Comparison App

An app that helps total beginners understand stocks. It compares companies side by side, so you can learn the key terms, see which numbers to watch, and make your own decisions.

**Try it here: https://stock-comparison-for-beginners.streamlit.app**

## Why I'm building it

I had a hard time getting started with stocks because there's so much jargon. A lot of the biggest apps and websites have useful information, but they're complicated and full of terms that beginners don't know yet. I wanted something that starts where I started: at zero.

## What works now

- Compare 2 to 5 companies by name or ticker (a company's short stock market name, like NKE for Nike)
- Type a brand, like Instagram, and the app finds the company that owns it
- Type a product or industry, like "running shoes", to compare its five biggest US-listed companies
- See price, 5-year return, 3-year revenue growth, revenue, EPS (profit per share) and P/E (what investors pay for $1 of yearly profit)
- See how each P/E compares with the other companies, plus PEG (P/E compared with expected growth) and a rough estimated return
- See how risky each stock has been: how bumpy the past year was, and its worst drop in 5 years
- Get a scorecard from 0 to 100 that ranks the companies, with the weights shown
- Use it as a web page that also works on a phone, with a chart of what $100 in each stock would have become
- Move sliders for risk comfort, years and amount to see which company matches your settings best, and why
- Find related stocks to look at next
- Read a short plain-English summary written by AI (Claude), which is checked for numbers that don't match the data
- Numbers that are missing or don't look right show as "not available" instead of a guess

Here's part of the result for Nike, Adidas and Lululemon on December 17, 2026:

```text
                  NKE   ADDYY    LULU
Price $         34.01   84.67   92.37
5-year return % -76.0   -35.8   -75.1
P/E              16.4    17.0     8.1
```

## What's coming

- Later: a watchlist that shows how political news and other outside events may be affecting a stock's price

## Run it yourself

You need Python 3.11 or newer.

```bash
pip install -r requirements.txt
streamlit run app.py
```

To use the terminal version instead, run `python compare.py`.

The AI summary is optional. To turn it on, put your own Claude API key in `.streamlit/secrets.toml`:

```toml
ANTHROPIC_API_KEY = "your-key"
```

## Good to know

- Data comes from Yahoo Finance through yfinance, a free unofficial tool, so numbers can be missing or wrong.
- I'm learning Python as I build this, with AI (Claude) helping me write the code.

**This app is educational only. It is not financial advice.**
