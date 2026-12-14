import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
import numen_sign as ns

ADDR = "0xb97573bd84d75e9ee93e9ae0acbf612e6b3cc105"
OTHER = "0x000000000000000000000000000000000000dead"


class TestAllowlist(unittest.TestCase):
    def test_kosong_tolak_semua(self):
        with self.assertRaises(ns.Reject):
            ns.validate_allowlist(ADDR, set())

    def test_di_luar_allowlist_ditolak(self):
        with self.assertRaises(ns.Reject):
            ns.validate_allowlist(OTHER, {ADDR})

    def test_di_allowlist_lolos_case_insensitive(self):
        ns.validate_allowlist(ADDR.upper().replace("0X", "0x"), {ADDR})


class TestBatasNilai(unittest.TestCase):
    def test_di_atas_batas_ditolak(self):
        with self.assertRaises(ns.Reject):
            ns.validate_value("0.02", 0.01)

    def test_tepat_batas_lolos(self):
        ns.validate_value("0.01", 0.01)

    def test_negatif_ditolak(self):
        with self.assertRaises(ns.Reject):
            ns.validate_value("-0.001", 0.01)

    def test_eth_to_wei(self):
        self.assertEqual(ns.eth_to_wei("0.01"), 10 ** 16)


class TestChain(unittest.TestCase):
    def test_chain_benar_lolos(self):
        ns.validate_chain(91342)

    def test_chain_salah_ditolak(self):
        for chain in (1, 56, 421614):
            with self.assertRaises(ns.Reject):
                ns.validate_chain(chain)


class TestEncode(unittest.TestCase):
    def test_transfer(self):
        data = ns.encode_call("transfer(address,uint256)", [ADDR, "1000"])
        # selector transfer = 0xa9059cbb
        self.assertTrue(data.startswith("0xa9059cbb"))
        self.assertIn(ADDR[2:], data)
        self.assertTrue(data.endswith(format(1000, "064x")))

    def test_balance_of(self):
        data = ns.encode_call("balanceOf(address)", [ADDR])
        self.assertTrue(data.startswith("0x70a08231"))

    def test_argumen_kurang_ditolak(self):
        with self.assertRaises(ns.Reject):
            ns.encode_call("transfer(address,uint256)", [ADDR])

    def test_address_invalid_ditolak(self):
        with self.assertRaises(ns.Reject):
            ns.encode_call("balanceOf(address)", ["bukan-alamat"])


class TestDryRunTidakBroadcast(unittest.TestCase):
    def _cfg(self):
        return {
            "PRIVATE_KEY": "", "RPC_URL": "https://sepolia-rpc.giwa.io",
            "CHAIN_ID": 91342, "DRY_RUN": True,
            "MAX_TX_VALUE_ETH": 0.01, "DAILY_LIMIT_ETH": 0.05,
            "ALLOWED_TO": {ADDR},
        }

    def test_dry_run_tidak_kirim(self):
        fake_w3 = mock.MagicMock()
        fake_w3.eth.call.return_value = b""
        fake_w3.eth.estimate_gas.return_value = 21000
        fake_w3.eth.gas_price = 10 ** 9
        args = mock.Mock(to=ADDR, value_eth="0", data="0x",
                         from_addr=OTHER, live=False)
        with mock.patch.object(ns, "_web3", return_value=fake_w3):
            rc = ns.cmd_send(self._cfg(), args)
        self.assertEqual(rc, 0)
        fake_w3.eth.send_raw_transaction.assert_not_called()

    def test_simulasi_revert_berhenti(self):
        fake_w3 = mock.MagicMock()
        fake_w3.eth.call.side_effect = Exception("execution reverted")
        args = mock.Mock(to=ADDR, value_eth="0", data="0x",
                         from_addr=OTHER, live=True)
        with mock.patch.object(ns, "_web3", return_value=fake_w3):
            with self.assertRaises(ns.Reject):
                ns.cmd_send(self._cfg(), args)
        fake_w3.eth.send_raw_transaction.assert_not_called()


class TestConfig(unittest.TestCase):
    def test_default_testnet_dry_run(self):
        cfg = config.load_config("/nonexistent/.env")
        self.assertEqual(cfg["CHAIN_ID"], 91342)
        self.assertTrue(cfg["DRY_RUN"])
        self.assertEqual(cfg["PRIVATE_KEY"], "")
        self.assertEqual(cfg["ALLOWED_TO"], set())


if __name__ == "__main__":
    unittest.main()
