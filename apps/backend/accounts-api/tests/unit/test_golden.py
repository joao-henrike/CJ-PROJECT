"""Equivalência com o código JS original, verificada contra vetores gerados pelo Node."""

import json
import math
import unittest
from pathlib import Path

from accounts_api.domain import display_holder, kind_for, mask_name
from accounts_api.params import MAX_OFFSET, parse_limit, parse_offset, parse_transaction_id

GOLDEN = json.loads((Path(__file__).parent / "golden" / "accounts_golden.json").read_text("utf-8"))
BILLERS = "BILLERS-0"


class MaskingGoldenTests(unittest.TestCase):
    def test_mask_name(self) -> None:
        for raw, expected in GOLDEN["mask_name"]:
            with self.subTest(raw=raw):
                self.assertEqual(mask_name(raw), expected)

    def test_display_holder(self) -> None:
        for account_number, full_name, expected in GOLDEN["display_holder"]:
            with self.subTest(account_number=account_number, full_name=full_name):
                self.assertEqual(
                    display_holder(account_number, full_name, billers_account_number=BILLERS), expected
                )

    def test_kind_for(self) -> None:
        for account_number, expected in GOLDEN["kind_for"]:
            with self.subTest(account_number=account_number):
                self.assertEqual(kind_for(account_number, billers_account_number=BILLERS), expected)


class ParameterParsingGoldenTests(unittest.TestCase):
    """Entradas como `3.7` produziam erro 500 no Node (LIMIT fracionário); aqui são truncadas."""

    def test_limit(self) -> None:
        for raw, expected in GOLDEN["limit"]:
            with self.subTest(raw=raw):
                self.assertEqual(parse_limit(raw), int(expected))

    def test_offset(self) -> None:
        for raw, expected in GOLDEN["offset"]:
            with self.subTest(raw=raw):
                js_value = math.inf if expected == "Infinity" else expected
                self.assertEqual(parse_offset(raw), int(min(js_value, MAX_OFFSET)))

    def test_transaction_id(self) -> None:
        for raw, expected in GOLDEN["transaction_id"]:
            with self.subTest(raw=raw):
                self.assertEqual(parse_transaction_id(raw), None if expected is None else int(expected))


if __name__ == "__main__":
    unittest.main()
