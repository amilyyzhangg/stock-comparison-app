# Day 15: get ready to ask an AI for a plain-English summary of the comparison
# This file doesn't contact any AI yet. It writes the request and checks the answer.

import re

from stock_data import labels

# The rules the AI must follow every time
instructions = """You explain stock comparisons to complete beginners, like a friendly, honest friend.

Rules:
- Use only the facts you are given. Don't add news, history or numbers from memory.
- Copy numbers as they are, or round them. Don't work out new ones.
- If something says "not available", say so or leave it out. Never guess it.
- Explain any finance word the first time you use it.
- Don't tell the reader to buy, sell or hold anything. Don't predict prices.
- If the top scores are within 5 points of each other, call it close.

Write under 200 words, with no headings or tables:
1. One sentence on the main difference between the companies.
2. One or two sentences on each company: a strength and a worry.
3. One thing these numbers can't tell you.
End with: Educational only, not financial advice."""


# Turn the table and scorecard into plain text the AI can read
def write_facts(results, scorecard, no_data):
    lines = []
    for ticker, numbers in results.items():
        lines.append(f"{numbers.get('Company', ticker)} ({ticker})")
        for label in labels:
            if label != "Company":
                lines.append(f"- {label}: {numbers.get(label, 'not available')}")
        if "Note" in numbers:
            lines.append(f"- Note: {numbers['Note']}")
        for part, score in scorecard[ticker].items():
            if f"{ticker} {part}" in no_data:
                lines.append(f"- {part} score: not enough data, so given a neutral 50")
            else:
                lines.append(f"- {part} score out of 100: {score:.0f}")
        lines.append("")
    lines.append("Scores only compare these companies with each other.")
    lines.append("A high Risk score means a calmer stock. A high Valuation score means a cheaper one.")
    return "\n".join(lines)


# Find every number in some text: "$1,200.50" -> "1200.50". Minus signs are ignored,
# because "fell 3.2%" and "-3.2%" mean the same thing.
def find_numbers(text):
    return [number.replace(",", "") for number in re.findall(r"\d[\d,]*\.?\d*", text)]


# List the numbers in the AI's summary that don't match any fact, even after rounding.
# It can't tell if a real number is used for the wrong company, so summaries still need reading.
def find_made_up_numbers(summary, facts):
    real = [float(number) for number in find_numbers(facts)]
    made_up = []
    for number in find_numbers(summary):
        number = number.rstrip(".")                                # "grew 11." ends a sentence
        decimals = len(number.split(".")[1]) if "." in number else 0
        allowed_gap = 0.5 * 10 ** -decimals + 1e-9                 # 46 is fine for 45.89
        if not any(abs(float(number) - fact) <= allowed_gap for fact in real):
            made_up.append(number)
    return made_up
