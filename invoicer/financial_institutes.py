
import json
import logging
import os


# ---------------------------------------------------------------------
log = logging.getLogger(__name__)


class Banks:

    def __init__(self):
        jsonpath = os.path.join(
            os.path.dirname(__file__),
            "financial_institutes.json"
        )
        with open(jsonpath) as fd:
            self.data = json.load(fd)

    def __getitem__(self, key):
        """lookup bank by BLZ"""
        if not key in self.data:
            raise ValueError(f"no financial institute with code {key}")

    def by_bic(self, bic):
        for bank in self.data.values():
            # pad to 11 chars
            if len(bic) < 11:
                bic = bic + ("X" * (11-len(bic)))

            if bank['bic'] == bic:
                return bank
        raise ValueError(f"no financial institute with BIC {bic}")
