# Day 3: get 5 years of daily prices for several companies

import pandas as pd

from stock_data import get_price_history

tickers = ["NKE", "ADDYY", "LULU"]

# Collect each company's prices in a dictionary
columns = {}
for ticker in tickers:
    prices = get_price_history(ticker)
    if prices.empty:
        print(f"Skipping {ticker}: no prices found")
    else:
        prices.index = prices.index.date     # keep the date, drop the time of day
        columns[ticker] = prices

# Build one table (a DataFrame): one column per company, one row per day
table = pd.DataFrame(columns).sort_index()
table.index.name = "Date"

print(table.head(3).round(2))    # first 3 rows
print(table.tail(3).round(2))    # last 3 rows
print("Rows and columns:", table.shape)
print("Missing prices:", table.isna().sum().sum())

# Save it as a file that Google Sheets can open
table.round(2).to_csv("price_history.csv")
print("Saved price_history.csv")
