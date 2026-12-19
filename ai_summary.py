# Day 15: ask an AI (Claude) for a plain-English summary of the comparison
# It sends only the numbers we worked out, then checks the numbers in the answer.

import os
import re
import tomllib
from pathlib import Path

import anthropic

from stock_data import labels

MODEL = "claude-haiku-5-5"        # Claude's cheapest model: well under 1 cent a summary
KEY_FILE = Path(__file__).parent / ".streamlit" / "secrets.toml"      # private, never on GitHub

# The rules the AI must follow every time
instructions = """You explain stock comparisons to complete beginners, like a friendly, honest friend.

Rules:
- Use only the facts you are given. Don't add news, history or numbers from memory.
- Copy numbers as they are, or round them. Don't work out new ones.
- If something says "not available", say so or leave it out. Never guess it.
- Explain any finance word the first time you use it.
- Don't tell the reader to buy, sell or hold anything. Don't predict prices.
- If the top scores are within 5 points of each other, call it close.
- Expected growth and estimated return are analysts' guesses, so call them that.
- A low P/E isn't a strength on its own when profit is expected to fall. Say it can be a warning.
- If a company has a Note, mention it in a few words.
- Say "fell 5%", not "grew -5%" or "a drop of -5%".

Write under 200 words in short plain paragraphs, with no headings, bold, lists or tables:
1. One sentence on the main difference between the companies.
2. One or two sentences on each company: a strength and a worry.
3. One thing these numbers can't tell you."""


product_instructions = """Someone typed a product, brand or type of business into a stock app.
Reply with the one industry from this list that its makers belong to, copied exactly, and nothing else.
If nothing fits, or it isn't a product, brand or business, reply NONE.

"""

brand_instructions = """Someone typed a brand into a stock app.
Reply with only the name of the stock market listed company that owns it today, such as "Meta Platforms" for Instagram.
If it isn't a brand you know, or its owner isn't listed on a stock market, reply NONE."""

# Turn the table and scorecard into plain text the AI can read
def write_facts(results, scorecard, no_data):
    lines = []
    for ticker, numbers in results.items():
        lines.append(f"{numbers.get('Company', ticker)} ({ticker})")
        for label in labels:
            value = numbers.get(label, "not available")
            if label == "Worst drop in 5 years %" and value != "not available":
                value = abs(value)                                 # "a drop of 68%", not "a drop of -68%"
            if label != "Company":
                lines.append(f"- {label}: {value}")
        if "Note" in numbers:
            lines.append(f"- Note: {numbers['Note']}")
        for part, score in scorecard[ticker].items():
            if f"{ticker} {part}" in no_data:
                lines.append(f"- {part} score: not enough data, so given a neutral 50")
            else:
                lines.append(f"- {part} score out of 100: {score:.0f}")
        lines.append("")
    lines.append("Scores only compare these companies with each other.")
    lines.append("5-year return includes dividends, so it isn't the same as the price change.")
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


# Read the private key: from its file on this computer, or from the website's private settings
# (Streamlit Cloud passes those on as an "environment variable"). None means it hasn't been added yet.
def get_key():
    try:
        key = tomllib.loads(KEY_FILE.read_text()).get("ANTHROPIC_API_KEY", "")
    except (OSError, tomllib.TOMLDecodeError):
        key = os.environ.get("ANTHROPIC_API_KEY", "")
    key = key.strip()
    return key if key.startswith("sk-ant-") else None


# Send one request to Claude and give back its text. None means it didn't finish an answer.
def ask_claude(client, facts, rules=instructions):
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,                                           # the most it can write, to limit cost
        system=rules,
        messages=[{"role": "user", "content": facts}],
    )
    if response.stop_reason != "end_turn":                         # it declined, or ran out of room
        return None
    text = "".join(block.text for block in response.content if block.type == "text")
    return text.strip() or None


# Which industry makes this product? "yoga mats" -> "Leisure". None means no match, or no AI.
def find_product_industry(product, industries, client=None):
    if client is None:
        key = get_key()
        if key is None:
            return None
        client = anthropic.Anthropic(api_key=key, timeout=30)
    answer = ask_claude(client, product, product_instructions + "\n".join(industries))
    return answer if answer in industries else None                # only accept a name from our list


# Which listed company owns this brand? "Instagram" -> "Meta Platforms". None means no match, or no AI.
def find_brand_owner(brand, client=None):
    if client is None:
        key = get_key()
        if key is None:
            return None
        client = anthropic.Anthropic(api_key=key, timeout=30)
    answer = ask_claude(client, brand, brand_instructions)
    if answer is None or answer.upper().startswith("NONE") or len(answer) > 60:
        return None
    return answer


# Gives (summary, problem). One of them is always None.
def get_summary(results, scorecard, no_data, client=None):
    if client is None:
        key = get_key()
        if key is None:
            return None, "no AI key has been added yet."
        client = anthropic.Anthropic(api_key=key, timeout=60)

    facts = write_facts(results, scorecard, no_data)
    try:
        for attempt in range(2):                                   # if a number looks wrong, try once more
            summary = ask_claude(client, facts)
            if summary and not find_made_up_numbers(summary, facts):
                return summary, None
    except anthropic.AuthenticationError:
        return None, "the AI key isn't working."
    except anthropic.RateLimitError:
        return None, "the AI is busy or has reached its limit. Try again later."
    except anthropic.APIConnectionError:
        return None, "couldn't reach the AI. Check your internet."
    except anthropic.APIError:                                     # for example, the credit has run out
        return None, "the AI had a problem, or its credit has run out."
    return None, "the AI's answer didn't pass our number check, so we left it out."
