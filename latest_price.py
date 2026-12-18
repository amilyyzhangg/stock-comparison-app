# Day 1: print one company's latest stock price

# 1. Borrow a ready-made tool that downloads stock data from Yahoo Finance
import yfinance as yf

# 2. Choose the company, using its ticker (its short stock market name)
ticker = "LULU"

# 3. Download the last 5 days of prices as a table, with one row per trading day
prices = yf.Ticker(ticker).history(period="5d")

# 4. Print the latest price, or a clear message if no data came back
if prices.empty:
    print("No price data came back. Check your internet and try again.")
else:
    latest_price = prices["Close"].iloc[-1]   # last row of the "Close" column
    latest_date = prices.index[-1].date()     # the day that price belongs to
    print(f"{ticker} latest price: ${latest_price:.2f} (from {latest_date})")
