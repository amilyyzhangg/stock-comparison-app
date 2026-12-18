# Day 16: the web page
# Start it with: streamlit run app.py
# Educational only, not financial advice.

import altair as alt
import pandas as pd
import streamlit as st

from ai_summary import get_summary
from industries import find_industries, get_biggest_companies
from scorecard import get_scorecard, weights
from stock_data import add_pe_vs_rivals, find_ticker, get_company_numbers, get_price_history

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


# "Cache" means remember the answer for an hour, so the page is faster
# and the same AI summary isn't paid for twice.
@st.cache_data(ttl=3600, show_spinner=False)
def load_company(ticker):
    numbers = get_company_numbers(ticker)
    if numbers is None:
        raise ValueError("no usable data")       # errors aren't remembered, so it can be tried again
    return numbers, get_price_history(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def load_summary(results, scorecard, no_data):
    summary, problem = get_summary(results, scorecard, no_data)
    if problem:
        raise ValueError(problem)
    return summary


@st.cache_data(ttl=3600, show_spinner=False)
def load_ticker(name):
    return find_ticker(name)


@st.cache_data(ttl=3600, show_spinner=False)
def load_industry(industry):
    return get_biggest_companies(industry)


# Two dollar signs on one line look like a maths formula to Streamlit, so mark them as plain text
def plain(text):
    return text.replace("$", "\\$")


# Turn what was typed into tickers. One name on its own means an industry.
def get_tickers(names):
    if len(names) == 1:
        industries = find_industries(names[0])
        if len(industries) == 0:
            st.warning("No industry found with that name. Try another word, or type 2 to 5 companies.")
            return []
        if len(industries) > 1:
            st.info("Which one do you mean? Type one of these: " + "; ".join(industries))
            return []
        st.write(f"The biggest US-listed companies in **{industries[0]}**:")
        return load_industry(industries[0])

    tickers = []
    for name in names:
        ticker = load_ticker(name)
        if ticker is None:
            st.warning(plain(f"Skipped {name}: no US-listed company found with that name."))
        elif ticker not in tickers:
            tickers.append(ticker)
    return tickers


# What $100 would have become, starting on the first day every company has a price
def show_chart(histories):
    prices = pd.DataFrame(histories).dropna()
    prices.index = prices.index.tz_localize(None)
    if len(prices) < 2:
        return
    growth = prices / prices.iloc[0] * 100
    st.subheader("What $100 would have become")
    st.caption(plain(f"If you had put $100 in each stock in {prices.index[0]:%B %Y}, with dividends reinvested. "
                     "The past doesn't tell you what happens next."))

    # The chart wants one row per company per day, so "melt" turns the wide table into a long one
    growth.index.name = "Date"
    rows = growth.round(2).reset_index().melt("Date", var_name="Company", value_name="Value")
    tickers = list(growth.columns)
    colors = alt.Scale(domain=tickers, range=line_colors[:len(tickers)])
    chart = alt.Chart(rows).mark_line(strokeWidth=2).encode(
        x=alt.X("Date:T", title=None),
        y=alt.Y("Value:Q", title="Value in dollars"),
        color=alt.Color("Company:N", scale=colors, legend=alt.Legend(orient="bottom", columns=3, title=None)),
        tooltip=["Company:N", "Date:T", alt.Tooltip("Value:Q", format="$.2f")],
    )
    st.altair_chart(chart, width="stretch")


def show_scorecard(scorecard, no_data):
    st.subheader("Scorecard")
    table = pd.DataFrame(scorecard).T.sort_values("Total", ascending=False).round().astype(int)
    st.table(table[["Total"] + list(weights)])
    parts = ", ".join(f"{part.lower()} {weight}%" for part, weight in weights.items())
    st.caption(f"Scores go from 0 to 100 and only compare these companies with each other. "
               f"The total is made of {parts}. A high risk score means a calmer stock. "
               "A high score isn't a reason to buy by itself.")
    if no_data:
        st.caption("Not enough data, so given a neutral 50: " + ", ".join(no_data))


def show_numbers(results):
    st.subheader("The numbers")
    table = pd.DataFrame(results).astype(object).fillna("not available").astype(str)
    for title, (explanation, rows) in groups.items():
        with st.expander(title, expanded=True):
            st.caption(plain(explanation))
            st.table(table.reindex(rows).fillna("not available"))
    for numbers in results.values():
        if "Note" in numbers:
            st.info(plain(numbers["Note"]))


def show_comparison(tickers):
    results = {}
    histories = {}
    for ticker in tickers:
        try:
            with st.spinner(f"Getting the numbers for {ticker}..."):
                results[ticker], histories[ticker] = load_company(ticker)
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

    show_scorecard(scorecard, no_data)
    show_chart(histories)
    show_numbers(results)


st.set_page_config(page_title="Stock Comparison", page_icon="📈")
st.title("Compare stocks in plain English")
st.write("Made for total beginners. Type 2 to 5 companies, or one industry like *running shoes*.")

with st.form("search"):
    answer = st.text_input("Companies or industry", "Nike, Adidas, Lululemon", max_chars=200)
    clicked = st.form_submit_button("Compare", type="primary")

if clicked:
    names = [name.strip() for name in answer.split(",") if name.strip()]
    if len(names) == 0 or len(names) > 5:
        st.warning("Please type 2 to 5 companies, or one industry.")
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
st.caption("**Educational only, not financial advice.** Data comes from Yahoo Finance and can be missing or wrong.")
