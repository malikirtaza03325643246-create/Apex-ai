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

    def test_reads_the_chain_in_bounded_ranges(self):
        asked = []
        def call(method, params):
            if method == "eth_blockNumber":
                return hex(5011)
            asked.append((int(params[0]["fromBlock"], 16), int(params[0]["toBlock"], 16)))
            return [{"transactionHash": "0xa"}]
        self.assertEqual(payments.listed("0x" + "1" * 40, 1000, call=call, step=2000, pause=lambda s: None), (["0xa"], 5001))
        self.assertEqual(asked, [(1000, 2999), (3000, 4999), (5000, 5000)])

class RateLimit(unittest.TestCase):
    def test_waits_through_a_rate_limit(self):
        answers, waits = [429, 429, "0x1"], []
        def call(method, params):
            a = answers.pop(0)
            if a == 429:
                raise payments.urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
            return a
        self.assertEqual(payments.patient("eth_blockNumber", [], call=call, pause=waits.append), "0x1")
        self.assertEqual(waits, [5, 15])


if __name__ == "__main__":
    unittest.main()
