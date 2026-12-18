# Day 2: print the latest price for several companies

from stock_data import get_price_history

# A list: several values kept in order inside one variable
# ADDYY is Adidas's US listing, so all three prices are in US dollars
tickers = ["NKE", "ADDYY", "LULU"]

for ticker in tickers:
    prices = get_price_history(ticker, "5d")
    if prices.empty:
        print(f"{ticker}: no price found")
    else:
        print(f"{ticker}: ${prices.iloc[-1]:.2f}")
