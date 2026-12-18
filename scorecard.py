# Day 13: turn the numbers into one score out of 100 for each company
# Scores only compare the companies in the table. They don't say whether to buy a stock.

# How much each part counts. These add up to 100.
weights = {"Growth": 30, "Valuation": 30, "Risk": 25, "Return": 15}

# The numbers used in each part, and whether a higher number is better
parts = {
    "Growth": [("Revenue growth % a year", True)],
    "Valuation": [("Usual P/E", False), ("PEG", False)],
    "Risk": [("Volatility % a year", False), ("Worst drop in 5 years %", True)],   # -20 beats -80
    "Return": [("Estimated return % a year", True)],
}

NEUTRAL = 50                      # the score for a part with no data: neither good nor bad
WORST = float("inf")              # infinity: worse than any real number


# Get one number for scoring. None means there's no data.
def get_value(numbers, label):
    if label in numbers:
        return numbers[label]
    # Some blanks are bad news and not missing data, so they count as the worst result
    if label == "Usual P/E" and numbers.get("EPS $", 1) <= 0:
        return WORST                                  # losing money
    if label == "Estimated return % a year" and numbers.get("Expected EPS growth %", 1) <= 0 \
            and numbers["Analysts"] >= 5:
        return -WORST                                 # profit expected to fall
    return None


# Score each company by how many of the others it beats: best gets 100, worst gets 0.
# A tie counts as half a win. A WORST result always gets 0, even if everyone has one.
def score_against_others(values, higher_is_better):
    scores = {}
    for ticker, value in values.items():
        wins = 0
        for other, other_value in values.items():
            if other == ticker:
                continue
            if value == other_value:
                wins += 0.5
            elif (value > other_value) == higher_is_better:
                wins += 1
        scores[ticker] = 0 if abs(value) == WORST else 100 * wins / (len(values) - 1)
    return scores


# Gives {ticker: {"Growth": ..., "Valuation": ..., "Risk": ..., "Return": ..., "Total": ...}},
# plus a list of the parts that had no data, such as "ADDYY Return"
def get_scorecard(results, weights=weights):
    scorecard = {ticker: {} for ticker in results}
    no_data = []
    for part, part_labels in parts.items():
        found = {ticker: [] for ticker in results}
        for label, higher_is_better in part_labels:
            values = {}
            for ticker, numbers in results.items():
                value = get_value(numbers, label)
                if value is not None:
                    values[ticker] = value
            if len(values) >= 2:                      # one company alone can't be compared
                for ticker, score in score_against_others(values, higher_is_better).items():
                    found[ticker].append(score)
        for ticker, scores in found.items():
            if scores:
                scorecard[ticker][part] = sum(scores) / len(scores)
            else:
                scorecard[ticker][part] = NEUTRAL
                no_data.append(f"{ticker} {part}")

    # Weighted average: each part's score times its weight
    for scores in scorecard.values():
        scores["Total"] = sum(scores[part] * weights[part] for part in weights) / sum(weights.values())
    return scorecard, no_data
