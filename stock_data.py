# The app's shared toolbox: every function that gets or works out stock data.
# The other files borrow from here, so a fix in this file fixes them all.

import logging

import yfinance as yf

# Hide yfinance's technical warnings. We print our own friendlier messages.
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

# Names that Yahoo's search gets wrong or misses
tickers_by_name = {
    "adidas": "ADDYY",
    "puma": "PUMSY",
    "on": "ONON",
    "on running": "ONON",
}

# The rows of the comparison table, in order
labels = ["Company", "Price $", "5-year return %", "Revenue $B", "EPS $", "P/E", "12 months to"]

# Yahoo's codes for US stock markets, so we pick listings priced in dollars
us_markets = ["NYQ", "NMS", "NGM", "NCM", "ASE", "OQX", "OQB", "PNK"]


# Turn what someone typed into a ticker: "Nike" -> "NKE"
def find_ticker(text):
    text = text.strip()
    if text.isupper():                       # all capitals, like LULU: already a ticker
        return text
    if text.lower() in tickers_by_name:
        return tickers_by_name[text.lower()]
    for match in yf.Search(text, news_count=0).quotes:
        if match.get("quoteType") == "EQUITY" and match.get("exchange") in us_markets:
            return match["symbol"]
    return None                              # None means "nothing found"


# Daily closing prices, oldest first. Adjusted for dividends and stock splits.
def get_price_history(ticker, period="5y"):
    return yf.Ticker(ticker).history(period=period)["Close"].dropna()


# How many US dollars one unit of another currency is worth today
def get_dollar_rate(currency):
    if currency == "USD":
        return 1
    return get_price_history(f"{currency}USD=X", "5d").iloc[-1]


# Find the newest 4 quarters (one full year) that have both revenue and EPS
def get_last_4_quarters(statement):
    lines = ["Total Revenue", "Diluted EPS"]
    if not set(lines).issubset(statement.index):
        return None
    quarters = statement.loc[lines].dropna(axis="columns").iloc[:, :4]   # newest comes first
    if len(quarters.columns) < 4:
        return None
    # 4 quarters in a row span about 9 months. If not, some are missing or half-yearly.
    days = (quarters.columns[0] - quarters.columns[3]).days
    if days < 250 or days > 300:
        return None
    return quarters


# Collect one company's numbers in a dictionary: label -> value
def get_company_numbers(ticker):
    prices = get_price_history(ticker)
    if prices.empty:
        print(f"Skipping {ticker}: no prices found. Check the spelling.")
        return None

    company = yf.Ticker(ticker)
    info = company.info
    if info.get("currency") != "USD":
        print(f"Skipping {ticker}: its price isn't in US dollars. Try its US listing.")
        return None

    price = prices.iloc[-1]
    numbers = {}
    numbers["Company"] = info.get("shortName", ticker)
    numbers["Price $"] = round(price, 2)

    # Only show a 5-year return if the stock has about 5 years of prices
    days_of_history = (prices.index[-1] - prices.index[0]).days
    if days_of_history > 1800:
        numbers["5-year return %"] = round((price / prices.iloc[0] - 1) * 100, 1)

    quarters = get_last_4_quarters(company.quarterly_income_stmt)
    currency = info.get("financialCurrency")
    if quarters is not None and currency:
        rate = get_dollar_rate(currency)
        revenue = quarters.loc["Total Revenue"].sum() * rate
        eps = quarters.loc["Diluted EPS"].sum() * rate
        numbers["Revenue $B"] = round(revenue / 1_000_000_000, 2)
        numbers["EPS $"] = round(eps, 2)
        if eps > 0:                                # no P/E for a company losing money
            numbers["P/E"] = round(price / eps, 1)
        numbers["12 months to"] = str(quarters.columns[0].date())
    return numbers
