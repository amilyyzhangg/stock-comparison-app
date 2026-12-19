# Days 16 and 17: the web page
# Start it with: streamlit run app.py
# Educational only, not financial advice.

import time
from collections import Counter
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st
from yfinance.exceptions import YFRateLimitError

from ai_summary import find_brand_owner, find_product_industry, get_summary
from fit import explain, get_top_match
from industries import find_industries, get_all_industries, get_biggest_companies
from scorecard import get_scorecard, weights
from stock_data import add_pe_vs_rivals, find_ticker, get_company_numbers, get_price_history, get_short_name

# The table is split into small groups, each with a plain-English explanation
groups = {
    "Growth: is it selling more?": (
        "Revenue is all the money from sales. EPS is the profit for each share. "
        "Expected growth is analysts' guess, so it often turns out wrong.",
        ["Revenue growth % a year", "Growth years", "Revenue $B", "EPS $", "12 months to",
         "Expected EPS growth %", "Analysts"]),
    "Valuation: is it expensive?": (
        "P/E is what investors pay for $1 of yearly profit. PEG compares P/E with expected growth. "
        "Lower means cheaper, but a very low P/E can be a warning that profit may fall.",
        ["Price $", "P/E", "P/E vs rivals %", "PEG"]),
    "Risk: how bumpy is the ride?": (
        "Volatility is how much the price swings in a year. Higher means bumpier. "
        "Worst drop is the biggest fall from a high point. Both describe the past.",
        ["Volatility % a year", "Typical daily move %", "Worst drop in 5 years %", "Worst drop dates"]),
    "Return: what did people earn?": (
        "5-year return includes dividends, which are cash paid to shareholders. "
        "Estimated return is a rough guess, not a promise.",
        ["5-year return %", "Dividend %", "Estimated return % a year"]),
}

line_colors = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]


HOURS = 6 * 3600                  # 6 hours, in seconds
AI_LIMIT = 100                    # the most AI answers a day for all visitors together, to protect the credit


# One shared counter for everyone using the page. It starts again each day, or if the app restarts.
@st.cache_resource
def get_ai_counter():
    return {"day": None, "used": 0}


def use_ai():
    counter = get_ai_counter()
    if counter["day"] != date.today():
        counter.update(day=date.today(), used=0)
    if counter["used"] >= AI_LIMIT:
        raise ValueError("the AI has reached its limit for today. Try again tomorrow.")
    counter["used"] += 1


# Yahoo sometimes fails for a moment, so wait 2 seconds and try once more
def try_twice(function, *inputs):
    try:
        return function(*inputs)
    except Exception:
        time.sleep(2)
        return function(*inputs)


# "Cache" means remember the answer for 6 hours, so the page is faster, Yahoo gets fewer requests,
# and the same AI summary isn't paid for twice.
@st.cache_data(ttl=HOURS, show_spinner=False)
def load_company(ticker):
    numbers = get_company_numbers(ticker)
    if numbers is None:
        raise ValueError("no usable data")       # errors aren't remembered, so it can be tried again
    return numbers, get_price_history(ticker)


@st.cache_data(ttl=HOURS, show_spinner=False)
def load_summary(results, scorecard, no_data):
    use_ai()
    summary, problem = get_summary(results, scorecard, no_data)
    if problem:
        raise ValueError(problem)
    return summary


@st.cache_data(ttl=HOURS, show_spinner=False)
def load_ticker(name):
    return try_twice(find_ticker, name)


@st.cache_data(ttl=HOURS, show_spinner=False)
def load_industry(industry, how_many=5):
    return try_twice(get_biggest_companies, industry, how_many)


@st.cache_data(ttl=HOURS, show_spinner=False)
def load_product_industry(product):
    use_ai()
    return find_product_industry(product, get_all_industries())


# A brand like Instagram isn't a listed company, so look for the company that owns it
@st.cache_data(ttl=HOURS, show_spinner=False)
def load_brand(brand):
    use_ai()
    owner = find_brand_owner(brand)
    return (owner, try_twice(find_ticker, owner)) if owner else (None, None)


# Two dollar signs on one line look like a maths formula to Streamlit, so mark them as plain text
def plain(text):
    return text.replace("$", "\\$")


# Turn what was typed into tickers. One name on its own means an industry or a product.
def get_tickers(names):
    if len(names) == 1:
        industries = find_industries(names[0])
        if len(industries) == 0:
            # Not an industry name, so ask the AI which industry makes this product
            try:
                industry = load_product_industry(names[0].lower())
            except Exception:                    # the AI is down, or today's limit is used up
                industry = None
            industries = [industry] if industry else []
            if industry:
                st.caption("That isn't an industry name, so the AI picked the closest one.")
        if len(industries) == 0:
            st.warning("Nothing found for that. Try another word, or type 2 to 5 companies.")
            return []
        if len(industries) > 1:
            st.info("Which one do you mean? Type one of these: " + "; ".join(industries))
            return []
        st.write(f"The biggest US-listed companies in **{industries[0]}**:")
        return list(load_industry(industries[0]))

    tickers = []
    for name in names:
        ticker = load_ticker(name)
        if ticker is None:
            try:
                owner, ticker = load_brand(name.lower())
            except Exception:                    # the AI is down, or today's limit is used up
                ticker = None
            if ticker:
                st.caption(plain(f"{name} isn't a listed company itself. The AI matched it to its owner, {owner}."))
        if ticker is None:
            st.warning(plain(f"Skipped {name}: no US-listed company found with that name."))
        elif ticker not in tickers:
            tickers.append(ticker)
    return tickers


# One column of prices per company, starting on the first day they all have a price
def line_up_prices(histories):
    prices = pd.DataFrame(histories).dropna()
    prices.index = prices.index.tz_localize(None)
    return prices


def show_chart(prices, names):
    if len(prices) < 2:
        return
    growth = (prices / prices.iloc[0] * 100).rename(columns=names)
    st.subheader("What $100 would have become")
    st.caption(plain(f"If you had put $100 in each stock in {prices.index[0]:%B %Y}, with dividends reinvested. "
                     "The past doesn't tell you what happens next."))

    # The chart wants one row per company per day, so "melt" turns the wide table into a long one
    growth.index.name = "Date"
    rows = growth.round(2).reset_index().melt("Date", var_name="Company", value_name="Value")
    companies = list(growth.columns)
    colors = alt.Scale(domain=companies, range=line_colors[:len(companies)])
    chart = alt.Chart(rows).mark_line(strokeWidth=2).encode(
        x=alt.X("Date:T", title=None),
        y=alt.Y("Value:Q", title="Value in dollars"),
        color=alt.Color("Company:N", scale=colors, legend=alt.Legend(orient="bottom", columns=2, title=None)),
        tooltip=["Company:N", "Date:T", alt.Tooltip("Value:Q", format="$.2f")],
    )
    st.altair_chart(chart, width="stretch")


def show_scorecard(scorecard, no_data, names):
    st.subheader("Scorecard")
    table = pd.DataFrame(scorecard).T.sort_values("Total", ascending=False).round().astype(int)
    st.table(table[["Total"] + list(weights)].rename(index=names))
    parts = ", ".join(f"{part.lower()} {weight}%" for part, weight in weights.items())
    st.caption(f"Scores go from 0 to 100 and only compare these companies with each other. "
               f"The total is made of {parts}. A high risk score means a calmer stock. "
               "A high score isn't a reason to buy by itself.")
    if no_data:
        no_data = [f"{names[item.split()[0]]} {item.split()[1]}" for item in no_data]     # "ADDYY Return"
        st.caption("Not enough data, so given a neutral 50: " + ", ".join(no_data))


def show_numbers(results, names):
    st.subheader("The numbers")
    table = pd.DataFrame(results).rename(columns=names).astype(object).fillna("not available").astype(str)
    for title, (explanation, rows) in groups.items():
        with st.expander(title, expanded=True):
            st.caption(plain(explanation))
            st.table(table.reindex(rows).fillna("not available"))
    for numbers in results.values():
        if "Note" in numbers:
            st.info(plain(numbers["Note"]))


# A "fragment" is a piece of the page that updates by itself.
# Moving a slider redoes only this part, so it's quick and never asks the AI again.
@st.fragment
def show_fit(results, prices, names):
    st.subheader("What fits me?")
    st.write("Move the sliders to see which of these companies matches your settings best.")
    comfort = st.select_slider("How much risk are you comfortable with?", ["Low", "Medium", "High"], "Medium")
    years = st.slider("How many years would you hold it?", 1, 10, 4)
    amount = st.slider("How much would you put in?", 100, 10_000, 1_000, step=100, format="$%d")

    top, score, close, fit_weights = get_top_match(results, comfort, years)
    strengths, worry = explain(top, results, fit_weights)
    with st.container(border=True):
        st.markdown(f"**Top match: {results[top]['Company']} ({top})**, {score:.0f} out of 100")
        st.markdown(plain("\n".join(f"- {text}" for text in strengths)))
        st.markdown(plain(f"**Watch out:** {worry}"))
        if close:
            st.markdown(f"**It's close:** {', '.join(names[ticker] for ticker in close)} scored within 5 points.")
        st.caption("Educational only, not financial advice.")
    if years < 3:
        st.info("Stocks can drop and take years to recover, so money you need within 3 years is at more risk.")

    parts = ", ".join(f"{part.lower()} {weight}%" for part, weight in fit_weights.items())
    st.caption(f"With your settings, the score is made of {parts}. "
               "More risk comfort and more years make growth count more. Less of them makes risk count more.")

    if len(prices) >= 2:
        worth = prices.iloc[-1] / prices.iloc[0] * amount
        st.write(plain(f"**${amount:,} put in each stock in {prices.index[0]:%B %Y} would be worth this today:**"))
        st.table(pd.DataFrame({"Worth today": [f"${value:,.0f}" for value in worth]}, index=worth.rename(names).index))
        st.caption("With dividends reinvested. The amount doesn't change the top match, "
                   "and the past doesn't tell you what happens next.")


# Other big companies in the industry that comes up most (or the first company's, if they all differ)
def show_related(results):
    industries = Counter(numbers["Industry"] for numbers in results.values() if numbers.get("Industry"))
    if not industries:
        return
    industry = industries.most_common(1)[0][0]
    try:
        companies = load_industry(industry, 10)
    except Exception:
        return                                   # nice to have, so carry on without it
    names = [numbers["Company"] for numbers in results.values()]
    related = [f"- {name} ({ticker})" for ticker, name in companies.items()
               if ticker not in results and name not in names]
    if related:
        st.subheader("Related stocks to look at next")
        st.write(f"Other big companies in **{industry}**. Type any of them in the box at the top to compare them.")
        st.markdown(plain("\n".join(related[:5])))


def show_comparison(tickers):
    results = {}
    histories = {}
    for ticker in tickers:
        try:
            with st.spinner(f"Getting the numbers for {ticker}..."):
                results[ticker], histories[ticker] = try_twice(load_company, ticker)
        except YFRateLimitError:
            st.warning(f"Skipped {ticker}: Yahoo Finance is getting too many requests. Try again in a few minutes.")
        except Exception:
            st.warning(f"Skipped {ticker}: couldn't get its data. Check the spelling, or try again later.")
    if len(results) < 2:
        st.error("Not enough companies to compare. Please try again.")
        return

    add_pe_vs_rivals(results)
    scorecard, no_data = get_scorecard(results)
    st.write(" vs ".join(f"**{numbers['Company']}** ({ticker})" for ticker, numbers in results.items()))

    st.subheader("In plain English")
    try:
        with st.spinner("Writing the summary..."):
            st.markdown(plain(load_summary(results, scorecard, no_data)))
        st.caption("Written by AI, so it can make mistakes. Check it against the numbers below.")
    except Exception as problem:
        # Our own messages are ValueErrors. Anything else stays hidden from visitors.
        reason = str(problem) if isinstance(problem, ValueError) else "something went wrong."
        st.info(f"No AI summary this time: {reason}")

    names = {ticker: get_short_name(numbers["Company"]) for ticker, numbers in results.items()}
    if len(set(names.values())) < len(names):        # two with the same name, so show tickers instead
        names = {ticker: ticker for ticker in results}
    show_scorecard(scorecard, no_data, names)
    prices = line_up_prices(histories)
    show_chart(prices, names)
    show_numbers(results, names)
    show_fit(results, prices, names)
    show_related(results)


st.set_page_config(page_title="Stock Comparison", page_icon="📈")
# Hide Streamlit's small hint inside the search box, because it covers long text on a phone
st.html("<style>[data-testid='InputInstructions'] {display: none}</style>")
st.title("Compare stocks in plain English")
st.write("Made for total beginners. Type 2 to 5 companies, or one product or industry, like *running shoes*.")

with st.form("search"):
    answer = st.text_input("Companies, a product or an industry", "Nike, Adidas, Lululemon", max_chars=200)
    clicked = st.form_submit_button("Compare", type="primary")

if clicked:
    names = [name.strip() for name in answer.split(",") if name.strip()]
    if len(names) == 0 or len(names) > 5:
        st.warning("Please type 2 to 5 companies, or one product or industry.")
    else:
        try:
            with st.spinner("Finding the companies..."):
                tickers = get_tickers(names)
        except Exception:
            tickers = []
            st.error("Couldn't search right now. Check your internet and try again.")
        if tickers:
            show_comparison(tickers)

st.divider()
st.caption("**Educational only, not financial advice.** Data comes from Yahoo Finance. "
           "It can be missing or wrong, and prices can be a few hours old.")
