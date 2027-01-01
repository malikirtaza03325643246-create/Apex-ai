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

class Endpoints(unittest.TestCase):
    def test_moves_to_the_next_endpoint_when_one_refuses(self):
        asked = []
        def ask(url, method, params):
            asked.append(url)
            if len(asked) < 3:
                raise OSError("429")
            return "0x1"
        self.assertEqual(payments.patient("eth_blockNumber", [], ask=ask, pause=lambda s: None), "0x1")
        self.assertEqual(asked, list(payments.ENDPOINTS[:3]))

    def test_fails_visibly_when_none_answers(self):
        def ask(url, method, params):
            raise OSError("down")
        with self.assertRaises(RuntimeError):
            payments.patient("eth_blockNumber", [], ask=ask, pause=lambda s: None)


if __name__ == "__main__":
    unittest.main()
