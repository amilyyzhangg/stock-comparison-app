# Day 6: find the biggest companies in an industry

import yfinance as yf
from yfinance import EquityQuery

from stock_data import get_full_name, us_markets

# Everyday words -> Yahoo's official industry name
everyday_names = {
    "shoes": "Footwear & Accessories",
    "sneakers": "Footwear & Accessories",
    "running shoes": "Footwear & Accessories",
    "athletic apparel": "Footwear & Accessories",
    "sportswear": "Footwear & Accessories",
    "clothes": "Apparel Retail",
    "clothing": "Apparel Retail",
    "fashion": "Apparel Retail",
    "cars": "Auto Manufacturers",
    "chips": "Semiconductors",
    "computer chips": "Semiconductors",
    "phones": "Consumer Electronics",
    "soda": "Beverages—Non-Alcoholic",
    "soft drinks": "Beverages—Non-Alcoholic",
    "beer": "Beverages—Brewers",
    "fast food": "Restaurants",
    "coffee": "Restaurants",
    "big banks": "Banks—Diversified",
    "hotels": "Lodging",
    "video games": "Electronic Gaming & Multimedia",
    "social media": "Internet Content & Information",
    "online shopping": "Internet Retail",
    "streaming": "Entertainment",
    "makeup": "Household & Personal Products",
    "snacks": "Packaged Foods",
    "supermarkets": "Grocery Stores",
    "medicine": "Drug Manufacturers—General",
}


# Turn what someone typed into a list of matching industry names
def find_industries(text):
    text = text.strip().lower()
    if text in everyday_names:
        return [everyday_names[text]]

    matches = []
    for industry in get_all_industries():
        if text == industry.lower():
            return [industry]                # an exact match wins
        if len(text) > 2 and text in industry.lower():
            matches.append(industry)
    return matches


# Every industry name Yahoo knows
def get_all_industries():
    # Yahoo groups its industry names by sector, so collect them all in one list
    all_industries = []
    for names in EquityQuery("eq", ["sector", "Technology"]).valid_values["industry"].values():
        all_industries.extend(names)
    return sorted(all_industries)


# The biggest companies in an industry, largest first: {ticker: name}
def get_biggest_companies(industry, how_many=5):
    search = EquityQuery("and", [
        EquityQuery("eq", ["industry", industry]),
        EquityQuery("is-in", ["exchange"] + us_markets),
    ])
    found = yf.screen(search, sortField="intradaymarketcap", sortAsc=False, size=50)["quotes"]

    companies = {}
    for company in found:
        ticker = company["symbol"]
        name = get_full_name(company, ticker)
        # Big companies are often listed more than once. Keep one listing each:
        # skip extra foreign listings (5 letters ending in F) and special "preferred" shares.
        is_extra_listing = (len(ticker) == 5 and ticker.endswith("F")) or "-P" in ticker
        if not is_extra_listing and name not in companies.values():
            companies[ticker] = name
        if len(companies) == how_many:
            break
    return companies
