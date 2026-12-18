# Compare 2 to 5 companies side by side, or the biggest companies in one industry
# Educational only, not financial advice.

import pandas as pd

from ai_summary import get_summary
from industries import find_industries, get_biggest_companies
from scorecard import get_scorecard, weights
from stock_data import add_pe_vs_rivals, find_ticker, get_company_numbers
from stock_data import get_price_history, get_volatility, labels


# Show how bumpy the whole US market was, so the companies have something to be compared with
def show_market_volatility():
    try:
        market = get_volatility(get_price_history("^GSPC"))      # ^GSPC is the S&P 500
    except Exception:
        return                                                   # nice to have, so carry on without it
    if market is not None:
        print(f"\nFor scale, the S&P 500 (500 big US companies) had volatility of {market[1]:.0f}%.")
        print("Higher means a bumpier ride. It covers the past year and can change.")
        print("Volatility and worst drop describe the past. Future risk can be different.")


# Print the scores, highest first, with the weights shown
def show_scorecard(results):
    scorecard, no_data = get_scorecard(results)
    table = pd.DataFrame(scorecard).T.sort_values("Total", ascending=False)
    table = table.rename(columns={part: f"{part} ({weight}%)" for part, weight in weights.items()})
    print("\nScorecard (0 to 100, compared only with each other):")
    print(table.round().astype(int).to_string())
    if no_data:
        print("Not enough data, so given a neutral 50:", ", ".join(no_data))
    print("A high score means better numbers than the others here. It isn't a reason to buy by itself.")
    return scorecard, no_data


# Print the AI's plain-English summary. Everything else still works without it.
def show_summary(results, scorecard, no_data):
    summary, problem = get_summary(results, scorecard, no_data)
    if problem:
        print("\nNo AI summary this time:", problem)
    else:
        print("\nIn plain English (written by AI, so it can make mistakes):")
        print(summary)


# Collect the numbers for every name, then print them as one table
def compare(names):
    results = {}
    for name in names:
        try:
            ticker = find_ticker(name)
            if ticker is None:
                print(f"Skipping {name}: no US-listed company found with that name.")
            elif ticker not in results:
                numbers = get_company_numbers(ticker)
                if numbers is not None:
                    results[ticker] = numbers
        except Exception:      # for example, the internet drops out
            print(f"Skipping {name}: something went wrong getting its data. "
                  "Check your internet, or try another company.")

    if len(results) < 2:
        print("Not enough companies to compare. Please try again.")
    else:
        add_pe_vs_rivals(results)
        print()
        print(pd.DataFrame(results).reindex(labels).astype(object).fillna("not available").to_string())
        for numbers in results.values():
            if "Note" in numbers:
                print("\nNote:", numbers["Note"])
        show_market_volatility()
        scorecard, no_data = show_scorecard(results)
        show_summary(results, scorecard, no_data)
        print("\nExpected growth and estimated return are rough guides based on analysts' guesses.")
        print("They often turn out wrong. They're left out when profit is expected to fall,")
        print("when growth looks too high to last, or when fewer than 5 analysts were asked.")
        print("Educational only, not financial advice.")


# One thing typed means an industry: find its biggest companies and compare them
def compare_industry(text):
    industries = find_industries(text)
    if len(industries) == 0:
        print(f"No industry found for '{text}'. Try another word, or type 2 to 5 companies.")
    elif len(industries) > 1:
        print("Which one do you mean? Type one of these next time:")
        for industry in industries:
            print(" -", industry)
    else:
        print(f"Biggest US-listed companies in {industries[0]}:")
        try:
            tickers = get_biggest_companies(industries[0])
        except Exception:
            print("Couldn't search. Check your internet and try again.")
            return
        compare(tickers)


answer = input("Type 2 to 5 companies separated by commas, or one industry: ")
names = [name.strip() for name in answer.split(",") if name.strip()]

if len(names) == 0 or len(names) > 5:
    print("Please type 2 to 5 companies, or one industry.")
elif len(names) == 1:
    compare_industry(names[0])
else:
    compare(names)
