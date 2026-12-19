# Checks the app's maths using made-up numbers with known answers. No internet needed.
# If a result is wrong, "assert" stops the script and shows which line failed.

from types import SimpleNamespace

import pandas as pd

from ai_summary import find_brand_owner, find_made_up_numbers, find_product_industry, get_summary, write_facts
from fit import explain, get_fit_weights, get_top_match
from scorecard import get_scorecard, score_against_others, weights
from stock_data import get_full_name, add_pe_vs_rivals, get_cagr, get_expected_growth, get_last_4_quarters, get_short_name
from stock_data import get_ongoing_eps, get_volatility, get_worst_drop, is_usable, roughly_agree

# 100 growing 10% a year for 3 years is 133.1
assert round(get_cagr(start=100, end=133.1, years=3), 4) == 0.10
assert get_cagr(start=100, end=50, years=1) == -0.5

# Four quarters in a row are accepted. A missing quarter isn't.
dates = pd.to_datetime(["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"])
statement = pd.DataFrame([[10.0] * 5, [1.0] * 5], index=["Total Revenue", "Diluted EPS"], columns=dates)
assert get_last_4_quarters(statement).loc["Total Revenue"].sum() == 40
assert get_last_4_quarters(statement.drop(columns=dates[1])) is None

# A split-off business that lost 150 turns a profit of 50 into a loss of 100. Take it out again.
statement.loc["Net Income Common Stockholders"] = [-100.0, 50, 50, 50, 50]
statement.loc["Net Income Discontinuous Operations"] = [-150.0, 0, 0, 0, 0]
statement.loc["Diluted EPS"] = [-2.0, 1, 1, 1, 1]
assert get_ongoing_eps(statement, get_last_4_quarters(statement)).sum() == 4

# A forecast going from $2.00 to $2.20 per share is 10% growth
forecast = pd.DataFrame({"low": [1, 1], "avg": [2, 2.2], "high": [3, 3], "numberOfAnalysts": [9, 8]}, index=["0y", "+1y"])
growth, analysts = get_expected_growth(forecast)
assert round(growth, 4) == 10 and analysts == 8
assert get_expected_growth(pd.DataFrame()) is None

# Only moderate growth from at least 5 analysts is usable
assert is_usable(10, 5)
assert not is_usable(10, 4) and not is_usable(25, 30) and not is_usable(-5, 30)

# 20 is double the middle of 8 and 12
companies = {"A": {"Usual P/E": 20}, "B": {"Usual P/E": 8}, "C": {"Usual P/E": 12}, "D": {}}
add_pe_vs_rivals(companies)
assert companies["A"]["P/E vs rivals %"] == 100 and "P/E vs rivals %" not in companies["D"]

assert roughly_agree(100, 110) and not roughly_agree(100, 500)

# A price that never moves has no volatility. One that swings 1% up and down has about 16% a year.
assert get_volatility(pd.Series([50.0] * 300)) == (0, 0)
swings = [100.0]
for day in range(300):
    swings.append(swings[-1] * (1.01 if day % 2 == 0 else 0.99))
assert round(get_volatility(pd.Series(swings))[1]) == 16
assert get_volatility(pd.Series([50.0] * 100)) is None       # not enough history

# The price climbs to 200, falls to 80 (a 60% drop), then recovers. The smaller early dip doesn't count.
days = pd.to_datetime(["2025-01-02", "2025-02-03", "2025-03-03", "2025-04-01", "2025-05-01"])
drop, when = get_worst_drop(pd.Series([100.0, 90, 200, 80, 210], index=days))
assert round(drop) == -60 and when == "Mar 2025 to Apr 2025"

# Best gets 100, worst gets 0, ties share the points
assert score_against_others({"A": 5, "B": 10, "C": 20}, True) == {"A": 0, "B": 50, "C": 100}
assert score_against_others({"A": 5, "B": 10, "C": 20}, False) == {"A": 100, "B": 50, "C": 0}
assert score_against_others({"A": 5, "B": 5}, True) == {"A": 50, "B": 50}
assert score_against_others({"A": float("inf"), "B": float("inf")}, False) == {"A": 0, "B": 0}

# A wins everything except return, where neither has data: 30 + 30 + 25 + half of 15 = 92.5
assert sum(weights.values()) == 100
companies = {
    "A": {"Revenue growth % a year": 9, "EPS $": 2, "Usual P/E": 10, "Volatility % a year": 20},
    "B": {"Revenue growth % a year": 1, "EPS $": -2, "Volatility % a year": 60},      # losing money
}
scorecard, no_data = get_scorecard(companies)
assert scorecard["A"]["Total"] == 92.5 and scorecard["B"]["Total"] == 7.5
assert no_data == ["A Return", "B Return"]

# The AI gets every company's facts, and blanks are labelled instead of hidden
companies = {
    "A": {"Company": "Alpha", "Revenue growth % a year": -3.2, "Revenue $B": 45.89, "Usual P/E": 77.7},
    "B": {"Company": "Beta", "Revenue growth % a year": 11.0},
}
scorecard, no_data = get_scorecard(companies)
facts = write_facts(companies, scorecard, no_data)
assert "Alpha (A)" in facts and "Beta (B)" in facts and "- PEG: not available" in facts
assert "- Return score: not enough data" in facts and "77.7" not in facts

# Real and rounded numbers pass. Invented ones are caught.
assert find_made_up_numbers("Sales fell 3.2% to about $46 billion. Beta grew 11.", facts) == []
assert find_made_up_numbers("Sales were $1,200 billion, up 8.5%.", facts) == ["1200", "8.5"]


# A pretend AI that gives the answers we choose, so testing is free
def pretend_ai(*answers, stop_reason="end_turn"):
    answers = list(answers)
    def create(**request):
        block = SimpleNamespace(type="text", text=answers.pop(0))
        return SimpleNamespace(stop_reason=stop_reason, content=[block])
    return SimpleNamespace(messages=SimpleNamespace(create=create))

# Good answers are kept. A made-up number gets one more try, then the summary is left out.
good, bad = "Alpha's sales fell 3.2%.", "Alpha's sales rose 987%."
assert get_summary(companies, scorecard, no_data, pretend_ai(good)) == (good, None)
assert get_summary(companies, scorecard, no_data, pretend_ai(bad, good)) == (good, None)
assert get_summary(companies, scorecard, no_data, pretend_ai(bad, bad))[0] is None
assert get_summary(companies, scorecard, no_data, pretend_ai("", "", stop_reason="refusal"))[0] is None

# The AI can only choose an industry from our list
assert find_product_industry("yoga mats", ["Leisure", "Tobacco"], pretend_ai("Leisure")) == "Leisure"
assert find_product_industry("zzz", ["Leisure", "Tobacco"], pretend_ai("NONE")) is None

# The sliders move points between Risk and Growth, and the total stays 100
assert get_fit_weights("Medium", 4) == weights
assert get_fit_weights("Low", 1) == {"Growth": 10, "Valuation": 30, "Risk": 45, "Return": 15}
assert get_fit_weights("High", 10) == {"Growth": 50, "Valuation": 30, "Risk": 5, "Return": 15}

# A cautious person matches the calm company. A patient risk-taker matches the fast-growing one.
companies = {
    "CALM": {"Revenue growth % a year": 2, "Usual P/E": 15, "Volatility % a year": 15},
    "FAST": {"Revenue growth % a year": 30, "Usual P/E": 15, "Volatility % a year": 60},
}
assert get_top_match(companies, "Low", 1)[0] == "CALM"
assert get_top_match(companies, "High", 10)[0] == "FAST"
strengths, worry = explain("FAST", companies, get_fit_weights("High", 10))
assert strengths == ["**Growth:** sales grew 30% a year, the strongest of the 2."]
assert worry.startswith("**Risk:** its price swings about 60%")

# Brands lead to their owner, or to nothing
assert find_brand_owner("instagram", pretend_ai("Meta Platforms")) == "Meta Platforms"
assert find_brand_owner("zzz", pretend_ai("NONE")) is None

# Company names are shortened, but never to almost nothing
assert get_short_name("Nike, Inc.") == "Nike" and get_short_name("Coca-Cola Company (The)") == "Coca-Cola"
assert get_full_name({"shortName": "Estee Lauder Companies, Inc. (T"}, "EL") == "Estee Lauder Companies, Inc."
assert get_short_name("The Estée Lauder Companies Inc.") == "Estée Lauder Companies"
assert get_short_name("Levi Strauss & Co") == "Levi Strauss" and get_short_name("On Holding AG") == "On Holding"

print("All maths checks passed.")
