# Day 17: find which company best matches someone's risk comfort and time
# It only compares the companies on the page. It doesn't say whether to buy one.

from scorecard import WORST, get_scorecard, get_value, score_against_others, weights

# How many points each choice moves from Risk to Growth (a minus moves them back)
comfort_shift = {"Low": -10, "Medium": 0, "High": 10}

# Each number we can give as a reason: its part of the scorecard, whether higher is better,
# the words for the best and worst result, and a sentence.
# abs() drops the minus sign, because "fell 3%" already says it went down.
reasons = {
    "Revenue growth % a year": ("Growth", True, "strongest", "weakest",
                                lambda n: f"sales {'grew' if n >= 0 else 'fell'} {abs(n)}% a year"),
    "Usual P/E": ("Valuation", False, "cheapest", "most expensive",
                  lambda n: f"investors pay about ${n:.0f} for $1 of its yearly profit"),
    "Volatility % a year": ("Risk", False, "calmest", "bumpiest",
                            lambda n: f"its price swings about {n}% in a year"),
    "Worst drop in 5 years %": ("Risk", True, "smallest", "biggest",
                                lambda n: f"its worst fall in 5 years was {abs(n):.0f}%"),
    "Estimated return % a year": ("Return", True, "highest", "lowest",
                                  lambda n: f"its rough estimated return is {n}% a year"),
}


# Low comfort or a short time makes Risk count more. High comfort or a long time makes Growth count more.
def get_fit_weights(comfort, years):
    shift = comfort_shift[comfort]
    if years < 3:
        shift -= 10
    elif years >= 5:
        shift += 10
    return weights | {"Growth": weights["Growth"] + shift, "Risk": weights["Risk"] - shift}


# "the cheapest of the 3", "2nd cheapest of the 5" or "the most expensive of the 3"
def get_rank_words(rank, how_many, best, worst):
    if rank == how_many:
        return f"the {worst} of the {how_many}"
    places = {1: "the", 2: "2nd", 3: "3rd"}
    return f"{places.get(rank, f'{rank}th')} {best} of the {how_many}"


# Gives up to 3 strengths, the most important first, and one worry
def explain(ticker, results, fit_weights):
    strengths, worries = [], []
    for label, (part, higher_is_better, best, worst, sentence) in reasons.items():
        values = {name: get_value(numbers, label) for name, numbers in results.items()}
        values = {name: value for name, value in values.items() if value is not None}
        if ticker not in values or len(values) < 2 or abs(values[ticker]) == WORST:
            continue
        mine = values[ticker]
        score = score_against_others(values, higher_is_better)[ticker]
        better = [v for v in values.values() if v != mine and (v > mine) == higher_is_better]
        text = f"**{part}:** {sentence(mine)}, {get_rank_words(len(better) + 1, len(values), best, worst)}"
        text += "." if len(values) == len(results) else " that have this number."
        if score > 50:
            strengths.append((score * fit_weights[part], part, text))
        elif score < 50:
            worries.append((score, text))

    strengths.sort(reverse=True)
    parts_seen, first_choice, spare = [], [], []           # one reason from each part before repeating a part
    for _, part, text in strengths:
        (spare if part in parts_seen else first_choice).append(text)
        parts_seen.append(part)

    numbers = results[ticker]
    worst_drop = numbers.get("Worst drop in 5 years %")
    if numbers.get("EPS $", 1) <= 0:
        worry = "It's losing money."
    elif numbers.get("Expected EPS growth %", 1) <= 0:
        worry = "Analysts expect its profit to fall, so a low price can be a warning and not a bargain."
    elif worries:
        worry = min(worries)[1]
    elif worst_drop is not None:
        worry = f"It has fallen {abs(worst_drop):.0f}% from a high before, and it could happen again."
    else:
        worry = "It has less than 5 years of prices, so there's less to judge it by."
    return (first_choice + spare)[:3], worry


# Gives the top match, its score, any companies within 5 points of it, and the weights used
def get_top_match(results, comfort, years):
    fit_weights = get_fit_weights(comfort, years)
    scorecard, _ = get_scorecard(results, fit_weights)
    ranked = sorted(scorecard, key=lambda ticker: scorecard[ticker]["Total"], reverse=True)
    top = ranked[0]
    top_score = scorecard[top]["Total"]
    close = [ticker for ticker in ranked[1:] if top_score - scorecard[ticker]["Total"] <= 5]
    return top, top_score, close, fit_weights
