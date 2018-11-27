#!/usr/bin/env python

# https://unece.org/sites/default/files/2023-10/rec20_Rev17e-2021.xlsx

import json
import sys
import pandas as pd

xlsx_path = sys.argv[1]

def parse_sheet(sheet):
    # open the sheet (adjust sheet name/index if necessary)
    df = pd.read_excel(xlsx_path, sheet_name=sheet, engine="openpyxl", dtype=str)
    # inspect columns (some files use columns like 'Code', 'Name', 'Symbol' or similar)
    print(f"columns: {df.columns.tolist()}")
    # typical mapping: code column might be 'Code' or 'Code element' and symbol 'Symbol' or 'Abbreviation'
    # adjust these column names to those printed above
    try:
        codes = df['Common Code']
    except KeyError:
        codes = df['Common\nCode']
    mapping = {}
    for n, code in enumerate(codes):
        mapping[code] = { "name": df['Name'][n], "symbol": df['Symbol'][n], "desc": df['Description'][n] }
    return mapping

mapping = parse_sheet(1)
mapping2 = parse_sheet(2)
mapping = { **mapping2, **mapping }

print("Test lookup \"KGM\" (should print \"kg\")")
print(mapping.get('KGM'))

# save as json
with open("cefact.json", "w") as fd:
    json.dump(mapping, fd, indent=4)
