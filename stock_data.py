# The app's shared toolbox: every function that gets or works out stock data.
# The other files borrow from here, so a fix in this file fixes them all.

import logging
from datetime import UTC, date, datetime
from statistics import median
from unicodedata import normalize

import yfinance as yf

# Hide yfinance's technical warnings. We print our own friendlier messages.
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

# Names that Yahoo's search gets wrong or misses
tickers_by_name = {
    "adidas": "ADDYY",
    "puma": "PUMSY",
    "on": "ONON",
    "on running": "ONON",
    "levi's": "LEVI",
    "levis": "LEVI",
    "coke": "KO",
    "zara": "IDEXY",
    "inditex": "IDEXY",
}

# Endings that make company names long without saying much
name_endings = {"inc", "corp", "corporation", "company", "co", "ltd", "limited", "plc", "ag", "se", "sa", "nv",
                "spa", "ab", "(publ)", "adr", "holdings", "holding", "group", "incorporated", "&"}

# The rows of the comparison table, in order
labels = ["Company", "Price $", "5-year return %", "Revenue growth % a year", "Growth years",
          "Revenue $B", "EPS $", "P/E", "P/E vs rivals %", "12 months to",
          "Expected EPS growth %", "Analysts", "PEG", "Dividend %", "Estimated return % a year",
          "Typical daily move %", "Volatility % a year", "Worst drop in 5 years %", "Worst drop dates"]

# One-time profits we found in company reports that Yahoo doesn't separate out.
# "quarter" is when it happened, so the note disappears once that quarter is over a year old.
one_time_profits = {
    "NKE": {"quarter": "2026-05-31", "eps": 0.52, "reason": "an expected refund of US tariffs"},
}

# Yahoo's codes for US stock markets, so we pick listings priced in dollars
us_markets = ["NYQ", "NMS", "NGM", "NCM", "ASE", "OQX", "OQB", "PNK"]


# Turn what someone typed into a ticker: "Nike" -> "NKE"
def find_ticker(text):
    # Yahoo's search can't read accents, so "Moët" becomes "Moet"
    text = normalize("NFKD", text.strip()).encode("ascii", "ignore").decode()
    if not text:                             # for example, a name in Chinese characters
        return None
    all_capitals = text.isupper()            # probably a ticker, like LULU
    if not all_capitals and text.lower() in tickers_by_name:
        return tickers_by_name[text.lower()]

    matches = yf.Search(text, news_count=0).quotes
    if all_capitals and text in [match["symbol"] for match in matches]:
        return text
    for match in matches:
        if match.get("quoteType") == "EQUITY" and match.get("exchange") in us_markets:
            # For capitals, only accept a company whose name has that word: NIKE -> Nike, Inc.
            if not all_capitals or text.lower() in match.get("shortname", "").lower():
                return match["symbol"]
    if all_capitals:
        return text                          # search found nothing, so try it as a ticker
    return None                              # None means "nothing found"


# Yahoo cuts short names off at about 30 letters, so use its long name for those
def get_full_name(info, ticker):
    name = info.get("shortName") or ticker
    if len(name) >= 29:
        name = info.get("longName") or name
    if "(" in name and ")" not in name:              # cut off inside a bracket, like "Inc. (T"
        name = name.split("(")[0].strip()
    return name


# "Nike, Inc." -> "Nike", so tables and charts are easy to read
def get_short_name(name):
    words = name.replace("(The)", "").replace(",", "").removeprefix("The ").split()
    while len(words) > 1 and words[-1].lower().replace(".", "") in name_endings:
        if len(" ".join(words[:-1])) < 3:        # keep "On Holding", because "On" looks like a mistake
            break
        words.pop()
    return " ".join(words)


# Daily closing prices, oldest first. Adjusted for dividends and stock splits.
def get_price_history(ticker, period="5y"):
    return yf.Ticker(ticker).history(period=period)["Close"].dropna()


# How bumpy the last year was. Gives the typical daily move and the yearly volatility, in %.
def get_volatility(prices):
    daily_changes = prices.pct_change().dropna().tail(252)   # about 252 trading days in a year
    if len(daily_changes) < 240:                             # listed for less than a year
        return None
    daily = daily_changes.std() * 100                        # std = standard deviation
    return daily, daily * 252 ** 0.5                         # ** 0.5 means "square root"


# Max drawdown: the worst fall from a high point to a later low point, in %, and when it happened
def get_worst_drop(prices):
    highest_so_far = prices.cummax()                         # the highest price up to each day
    drops = (prices / highest_so_far - 1) * 100              # how far below that high each day was
    low_date = drops.idxmin()                                # the day with the deepest drop
    high_date = prices[:low_date].idxmax()                   # the high point before it
    return drops.min(), f"{high_date:%b %Y} to {low_date:%b %Y}"


# How many US dollars one unit of another currency is worth today
def get_dollar_rate(currency):
    if currency == "USD":
        return 1
    rates = get_price_history(f"{currency}USD=X", "5d")
    if rates.empty:
        return None
    return rates.iloc[-1]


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
    ongoing_share = (profit - discontinued) / profit.where(profit != 0)   # never divide by 0
    return eps * ongoing_share.fillna(1)                   # 1 means nothing to take out


# True if two versions of the same number are within about 30% of each other
def roughly_agree(ours, yahoos):
    if yahoos is None:
        return True                        # nothing to compare with
    return abs(ours - yahoos) <= 0.3 * abs(yahoos)


# Revenue and EPS for the last 12 months in US dollars, and the date they run to.
# Gives None if the numbers are missing or don't look right.
def get_last_year(info, statement):
    currency = info.get("financialCurrency")
    total_revenue, total_eps = info.get("totalRevenue"), info.get("trailingEps")
    quarters = get_last_4_quarters(statement)

    if quarters is not None and currency:
        rate = get_dollar_rate(currency)
        if rate is None:
            return None
        revenue = quarters.loc["Total Revenue"].sum()
        eps = get_ongoing_eps(statement, quarters).sum() * rate
        # Check against Yahoo's own totals. A big gap means a currency mix-up or bad data.
        if not roughly_agree(revenue, total_revenue) or not roughly_agree(eps, total_eps):
            return None
        return revenue * rate, eps, quarters.columns[0].date()

    # A quarter is missing, so use Yahoo's totals. Only for companies that report in dollars,
    # because Yahoo's exchange rates can be out of date.
    if currency == "USD" and total_revenue and total_eps and info.get("mostRecentQuarter"):
        return total_revenue, total_eps, datetime.fromtimestamp(info["mostRecentQuarter"], UTC).date()
    return None


# The one-time profit per share inside the 12 months up to end_date (0 if there is none)
def get_one_time_eps(ticker, end_date):
    item = one_time_profits.get(ticker)
    if item is None:
        return 0
    days_ago = (end_date - date.fromisoformat(item["quarter"])).days
    if days_ago < 0 or days_ago > 300:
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


# Compare each P/E with the middle P/E (the median) of the other companies.
# Uses the P/E without one-time profits, so the comparison is fair.
def add_pe_vs_rivals(results):
    for ticker, numbers in results.items():
        rival_pes = []
        for other, other_numbers in results.items():
            if other != ticker and "Usual P/E" in other_numbers:
                rival_pes.append(other_numbers["Usual P/E"])
        if "Usual P/E" in numbers and rival_pes:
            middle = median(rival_pes)
            numbers["P/E vs rivals %"] = round((numbers["Usual P/E"] / middle - 1) * 100)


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
    numbers["Company"] = get_full_name(info, ticker)
    numbers["Price $"] = round(price, 2)
    # Yahoo writes the same industry two ways: "Banks - Regional" and "Banks—Regional"
    numbers["Industry"] = (info.get("industry") or "").replace(" - ", "—")

    # Only show 5-year numbers if the stock has about 5 years of prices
    days_of_history = (prices.index[-1] - prices.index[0]).days
    if days_of_history > 1800:
        numbers["5-year return %"] = round((price / prices.iloc[0] - 1) * 100, 1)
        worst_drop, drop_dates = get_worst_drop(prices)
        numbers["Worst drop in 5 years %"] = round(worst_drop, 1)
        numbers["Worst drop dates"] = drop_dates

    volatility = get_volatility(prices)
    if volatility is not None:
        numbers["Typical daily move %"] = round(volatility[0], 1)
        numbers["Volatility % a year"] = round(volatility[1])

    # Growth is worked out in the company's own currency, so exchange rates don't distort it
    revenue_growth = get_revenue_growth(company.income_stmt)
    if revenue_growth is not None:
        numbers["Revenue growth % a year"] = round(revenue_growth[0] * 100, 1)
        numbers["Growth years"] = revenue_growth[1]

    last_year = get_last_year(info, company.quarterly_income_stmt)
    if last_year is not None:
        revenue, eps, end_date = last_year
        numbers["Revenue $B"] = round(revenue / 1_000_000_000, 2)
        numbers["EPS $"] = round(eps, 2)
        numbers["12 months to"] = str(end_date)
        if eps > 0:                                # no P/E for a company losing money
            numbers["P/E"] = round(price / eps, 1)

        # "Usual P/E" leaves out one-time profits. It's used for the rivals comparison and PEG.
        one_time = get_one_time_eps(ticker, end_date)
        usual_eps = eps - one_time
        if usual_eps > 0:
            numbers["Usual P/E"] = price / usual_eps
            if one_time > 0:
                reason = one_time_profits[ticker]["reason"]
                numbers["Note"] = (f"{ticker}'s EPS includes a one-time ${one_time} from {reason}. Without it, "
                                   f"its P/E would be about {price / usual_eps:.1f}. The rivals comparison "
                                   "and PEG use that number.")

    # Yearly dividend per share as a % of today's price (Yahoo's own % uses an older price)
    dividend = (info.get("dividendRate") or 0) / price * 100
    numbers["Dividend %"] = round(dividend, 1)
    expected = get_expected_growth(company.earnings_estimate)
    if expected is not None:
        growth, analysts = expected
        numbers["Expected EPS growth %"] = round(growth, 1)
        numbers["Analysts"] = analysts
        if is_usable(growth, analysts):
            numbers["Estimated return % a year"] = round(get_estimated_return(dividend, growth), 1)
            if "Usual P/E" in numbers:
                numbers["PEG"] = round(get_peg(numbers["Usual P/E"], growth), 1)
    return numbers
