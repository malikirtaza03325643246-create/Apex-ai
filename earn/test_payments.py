import unittest
from unittest import mock
from decimal import Decimal
import payments

class Watch(unittest.TestCase):
    def run_check(self, amount, data):
        with mock.patch.object(payments.money, "usdc_received", return_value=Decimal(amount)):
            return payments.check("0x" + "1" * 40, ["0xa"], {}, call=lambda m, p: {"input": data})["0xa"]["kind"]

    def test_only_a_relayed_price_payment_counts_as_a_sale(self):
        self.assertEqual(self.run_check("0.001", "0xe3ee160e00"), "api-price payment")
        self.assertEqual(self.run_check("0.001", "0xa9059cbb00"), "other incoming USDC")
        self.assertEqual(self.run_check("5", "0xe3ee160e00"), "other incoming USDC")

    def test_unconfirmed_is_not_recorded(self):
        with mock.patch.object(payments.money, "usdc_received", side_effect=ValueError("2 confirmations")):
            self.assertEqual(payments.check("0x", ["0xa"], {}, call=None), {})

    def test_address_comes_from_worker_config(self):
        self.assertRegex(payments.wallet(), r"^0x[0-9a-fA-F]{40}$")

    def test_pages_are_followed(self):
        pages = [{"items": [{"transaction_hash": "0xb"}], "next_page_params": {"index": 1}}, {"items": [{"tx_hash": "0xa"}]}]
        self.assertEqual(payments.listed("0x1", get=lambda url: pages.pop(0)), ["0xa", "0xb"])

if __name__ == "__main__":
    unittest.main()
