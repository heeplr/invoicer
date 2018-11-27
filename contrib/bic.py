#!/usr/bin/env python

""""
convert official bank code table to JSON

1. visit: https://www.bundesbank.de/de/aufgaben/unbarer-zahlungsverkehr/serviceangebot/bankleitzahlen/
2. go to "Download" page
3. blz-aktuell-csv-data.csv
4. launch: "$ python bic.py blz-aktuell-csv-data.csv"
"""

import csv
import json
import sys


csvfile = sys.argv[1]
fieldnames = []
result = {}
with open(csvfile, "r", encoding="latin") as fd:
    reader = csv.DictReader(fd, delimiter=";", quotechar='"')

    for row in reader:
        # we index by BLZ and thus throw away some doubles
        # if we ever need all rows, then "Datensatznummer"
        # seems to be unique.
        blz = row['Bankleitzahl']
        del(row['Bankleitzahl'])
        # remove some unneeded fields
        del(row['Merkmal'])
        del(row['Prüfzifferberechnungsmethode'])
        del(row['Änderungskennzeichen'])
        del(row['Bankleitzahllöschung'])
        del(row['Nachfolge-Bankleitzahl'])
        del(row['Datensatznummer'])

        # rename keys
        row['name'] = row.pop("Bezeichnung")
        row['postcode'] = row.pop("PLZ")
        row['city_name'] = row.pop("Ort")
        row['shortname'] = row.pop("Kurzbezeichnung")
        row['pan'] = row.pop("PAN")
        row['bic'] = row.pop("BIC")

        # store row
        result[blz] = row


with open("financial_institutes.json", "w") as fd:
    json.dump(result, fd, indent=4)
