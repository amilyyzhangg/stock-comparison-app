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
          "Revenue $B", "EPS $", "P/E", "P/E vs rivals %", "12 months to",
          "Expected EPS growth %", "Analysts", "PEG", "Dividend %", "Estimated return % a year"]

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


# The one-time profit per share inside the 12 months we used (0 if there is none)
def get_one_time_eps(ticker, quarters):
    item = one_time_profits.get(ticker)
    if item is None or item["quarter"] not in [str(date.date()) for date in quarters.columns]:
        return 0
    return item["eps"]


# What analysts expect: EPS growth from this financial year to the next, and how many were asked
def get_expected_growth(forecasts):
    if forecasts.empty or not {"0y", "+1y"}.issubset(forecasts.index):
        return None                        # nobody has published a forecast
    this_year, next_year = forecasts.loc["0y"], forecasts.loc["+1y"]
    for year in [this_year, next_year]:
        # Yahoo's average is sometimes outside its own low-to-high range. Don't trust it then.
        if not year["low"] <= year["avg"] <= year["high"] or not year["numberOfAnalysts"] > 0:
            return None
    if this_year["avg"] <= 0:              # growth from a loss has no useful meaning
        return None
    growth = (next_year["avg"] / this_year["avg"] - 1) * 100
    return growth, int(next_year["numberOfAnalysts"])


# One year's forecast only makes a useful guide if profit is expected to grow,
# by an amount that could keep going, and enough analysts were asked.
def is_usable(growth, analysts):
    return 0 < growth <= 20 and analysts >= 5


# PEG: the P/E divided by expected growth
def get_peg(pe, growth):
    return pe / growth


# A rough guide, not a forecast: the dividend plus expected profit growth
def get_estimated_return(dividend, growth):
    return dividend + growth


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
    usual_pe = None
    numbers = {}
    numbers["Company"] = info.get("shortName", ticker)
    numbers["Price $"] = round(price, 2)

    # Only show a 5-year return if the stock has about 5 years of prices
    days_of_history = (prices.index[-1] - prices.index[0]).days
    if days_of_history > 1800:
        numbers["5-year return %"] = round((price / prices.iloc[0] - 1) * 100, 1)

    # Growth is worked out in the company's own currency, so exchange rates don't distort it
    revenue_growth = get_revenue_growth(company.income_stmt)
    if revenue_growth is not None:
        numbers["Revenue growth % a year"] = round(revenue_growth[0] * 100, 1)
        numbers["Growth years"] = revenue_growth[1]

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

        # Leave out any one-time profit before working out the PEG
        one_time = get_one_time_eps(ticker, quarters)
        usual_eps = eps - one_time
        if one_time > 0 and usual_eps > 0:
            reason = one_time_profits[ticker]["reason"]
            numbers["Note"] = (f"{ticker}'s EPS includes a one-time ${one_time} from {reason}. "
                               f"Without it, its P/E would be about {price / usual_eps:.1f}.")
        if usual_eps > 0:
            usual_pe = price / usual_eps

    dividend = info.get("dividendYield") or 0              # already a percentage
    numbers["Dividend %"] = round(dividend, 1)
    expected = get_expected_growth(company.earnings_estimate)
    if expected is not None:
        growth, analysts = expected
        numbers["Expected EPS growth %"] = round(growth, 1)
        numbers["Analysts"] = analysts
        if is_usable(growth, analysts):
            numbers["Estimated return % a year"] = round(get_estimated_return(dividend, growth), 1)
            if usual_pe is not None:
                numbers["PEG"] = round(get_peg(usual_pe, growth), 1)
    return numbers
