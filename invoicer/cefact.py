
import json
import logging
import os


class CEFACT:
    """
    CEFACT unit code handling
    https://github.com/uncefact/
    https://unece.org/sites/default/files/2023-10/rec20_Rev17e-2021.xlsx
    """

    def __init__(self):
        jsonpath = os.path.join(os.path.dirname(__file__), "cefact.json")
        with open(jsonpath) as fd:
            self.units = json.load(fd)

    def name(self, unit_code):
        """lookup name from unit code"""
        return self._lookup(unit_code, "name")

    def description(self, unit_code):
        """lookup description from unit code"""
        return self._lookup(unit_code, "desc")

    def symbol(self, unit_code):
        """lookup symbol from unit code"""
        return self._lookup(unit_code, "symbol")

    def _lookup(self, unit_code, key):
        if unit_code not in self.units:
            raise ValueError(f"unknown code: {unit_code}")

        value = self.units[unit_code][key]
        if not isinstance(key, str):
            raise ValueError(f"code \"{unit_code}\" has no {key}.")

        return value



# ---------------------------------------------------------------------
log = logging.getLogger(__name__)
