# The app's shared toolbox: every function that gets or works out stock data.
# The other files borrow from here, so a fix in this file fixes them all.

import logging
from statistics import median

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
labels = ["Company", "Price $", "5-year return %", "Revenue growth % a year", "Growth years",
          "Revenue $B", "EPS $", "P/E", "P/E vs rivals %", "12 months to"]

# One-time profits we found in company reports that Yahoo doesn't separate out.
# "quarter" is when it happened, so the note disappears once that quarter is over a year old.
one_time_profits = {
    "NKE": {"quarter": "2026-05-31", "eps": 0.52, "reason": "an expected refund of US tariffs"},
}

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


# CAGR: the steady yearly growth rate that turns the start value into the end value
def get_cagr(start, end, years):
    return (end / start) ** (1 / years) - 1


# Yearly revenue growth over the last 3 years, plus the years it covers
def get_revenue_growth(statement):
    if "Total Revenue" not in statement.index:
        return None
    revenue = statement.loc["Total Revenue"].dropna()      # one value per year, newest first
    if len(revenue) < 4:                                   # 3 years of growth needs 4 yearly values
        return None
    end_date, start_date = revenue.index[0], revenue.index[3]
    if end_date.year - start_date.year != 3 or revenue.iloc[3] <= 0:
        return None
    growth = get_cagr(start=revenue.iloc[3], end=revenue.iloc[0], years=3)
    return growth, f"{start_date:%b %Y} to {end_date:%b %Y}"


# Earnings per share from the ongoing business only.
# Takes out businesses the company has sold or split off ("discontinued operations").
def get_ongoing_eps(statement, quarters):
    eps = quarters.loc["Diluted EPS"]
    lines = ["Net Income Common Stockholders", "Net Income Discontinuous Operations"]
    if not set(lines).issubset(statement.index):
        return eps
    profit = statement.loc[lines[0], quarters.columns]
    discontinued = statement.loc[lines[1], quarters.columns].fillna(0)
    ongoing_share = ((profit - discontinued) / profit).fillna(1)   # 1 means nothing to take out
    return eps * ongoing_share


# If a one-time profit is inside the 12 months we used, explain how it changes the P/E
def get_one_time_note(ticker, price, eps, quarters):
    item = one_time_profits.get(ticker)
    if item is None or item["quarter"] not in [str(date.date()) for date in quarters.columns]:
        return None
    eps_without = eps - item["eps"]
    if eps_without <= 0:
        return None
    return (f"{ticker}'s EPS includes a one-time ${item['eps']} from {item['reason']}. "
            f"Without it, its P/E would be about {price / eps_without:.1f}.")


# Compare each P/E with the middle P/E (the median) of the other companies
def add_pe_vs_rivals(results):
    for ticker, numbers in results.items():
        rival_pes = []
        for other, other_numbers in results.items():
            if other != ticker and "P/E" in other_numbers:
                rival_pes.append(other_numbers["P/E"])
        if "P/E" in numbers and rival_pes:
            middle = median(rival_pes)
            numbers["P/E vs rivals %"] = round((numbers["P/E"] / middle - 1) * 100)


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

    # Growth is worked out in the company's own currency, so exchange rates don't distort it
    growth = get_revenue_growth(company.income_stmt)
    if growth is not None:
        numbers["Revenue growth % a year"] = round(growth[0] * 100, 1)
        numbers["Growth years"] = growth[1]

    statement = company.quarterly_income_stmt
    quarters = get_last_4_quarters(statement)
    currency = info.get("financialCurrency")
    if quarters is not None and currency:
        rate = get_dollar_rate(currency)
        revenue = quarters.loc["Total Revenue"].sum() * rate
        eps = get_ongoing_eps(statement, quarters).sum() * rate
        numbers["Revenue $B"] = round(revenue / 1_000_000_000, 2)
        numbers["EPS $"] = round(eps, 2)
        if eps > 0:                                # no P/E for a company losing money
            numbers["P/E"] = round(price / eps, 1)
        numbers["12 months to"] = str(quarters.columns[0].date())
        note = get_one_time_note(ticker, price, eps, quarters)
        if note is not None:
            numbers["Note"] = note
    return numbers
