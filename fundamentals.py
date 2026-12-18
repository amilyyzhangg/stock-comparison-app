# Day 4: revenue, earnings per share (EPS) and P/E for several companies

import pandas as pd

from stock_data import get_company_numbers

tickers = ["NKE", "ADDYY", "LULU"]

results = {}
for ticker in tickers:
    numbers = get_company_numbers(ticker)
    if numbers is not None:
        results[ticker] = numbers

# .T flips the table, so each company is a row instead of a column
table = pd.DataFrame(results).T
columns = ["Price $", "Revenue $B", "EPS $", "P/E", "12 months to"]
print(table.reindex(columns=columns).fillna("not available").to_string())
