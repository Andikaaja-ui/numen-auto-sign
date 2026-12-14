#!/usr/bin/env python3
"""numen-auto-sign — tanda tangan transaksi testnet GIWA Sepolia untuk Numen.

Tool ini menandatangani transaksi on-chain secara lokal untuk garapan
Numen testnet (testnet.numen.cash) di GIWA Sepolia (chain 91342).
Explorer: https://sepolia-explorer.giwa.io

PERINGATAN: TESTNET SAJA. Chain dikunci ke 91342; chain lain ditolak.
Test ETH tidak punya nilai, tapi kebiasaan aman tetap dijaga:
  - Dry-run adalah default: simulasi + ringkasan saja, TIDAK broadcast.
  - Live hanya dengan flag --live DAN ketik "YA" di prompt.
  - Tujuan harus ada di allowlist ALLOWED_TO (.env). Kosong = tolak semua.
  - Nilai per tx dan per hari dibatasi (default 0,01 / 0,05 test ETH).
  - Simulasi eth_call dulu; kalau revert/gagal, BERHENTI, tidak broadcast.
  - Error RPC setelah broadcast: TIDAK retry otomatis. Cek explorer dulu.

Kunci privat TIDAK PERNAH ada di repo ini. File .env diisi sendiri oleh
pemilik wallet dan tidak pernah di-commit (lihat .gitignore).
Signature lengkap TIDAK PERNAH di-log (hanya prefix tx hash).
"""

import argparse
import json
import os
import sys
from datetime import date
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config

CHAIN_ID = config.ALLOWED_CHAIN_ID
EXPLORER = "https://sepolia-explorer.giwa.io"
STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "state", "daily.json")


# ---------------------------------------------------------------- validasi
class Reject(Exception):
    """Transaksi ditolak aturan pengaman."""


def validate_chain(chain_id):
    if int(chain_id) != CHAIN_ID:
        raise Reject(
            f"Chain {chain_id} ditolak. Tool ini hanya untuk GIWA Sepolia "
            f"testnet (chain {CHAIN_ID}).")


def validate_allowlist(to, allowed_to):
    if not allowed_to:
        raise Reject(
            "ALLOWED_TO kosong di .env — semua tujuan ditolak. "
            "Isi dulu alamat kontrak Numen yang sudah diverifikasi.")
    if (to or "").strip().lower() not in allowed_to:
        raise Reject(f"Tujuan {to} tidak ada di allowlist ALLOWED_TO.")


def eth_to_wei(value_eth):
    return int(Decimal(str(value_eth)) * Decimal(10 ** 18))


def validate_value(value_eth, max_tx_eth):
    if Decimal(str(value_eth)) < 0:
        raise Reject("Nilai tidak boleh negatif.")
    if Decimal(str(value_eth)) > Decimal(str(max_tx_eth)):
        raise Reject(
            f"Nilai {value_eth} ETH melebihi batas per tx "
            f"{max_tx_eth} ETH (MAX_TX_VALUE_ETH).")


def _load_daily():
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    today = date.today().isoformat()
    if data.get("date") != today:
        data = {"date": today, "spent_wei": 0}
    return data


def validate_daily(value_eth, daily_limit_eth):
    spent = Decimal(_load_daily()["spent_wei"]) / Decimal(10 ** 18)
    if spent + Decimal(str(value_eth)) > Decimal(str(daily_limit_eth)):
        raise Reject(
            f"Total hari ini {spent} + {value_eth} ETH melebihi batas "
            f"harian {daily_limit_eth} ETH (DAILY_LIMIT_ETH).")


def record_daily(value_eth):
    data = _load_daily()
    data["spent_wei"] += eth_to_wei(value_eth)
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f)


# ---------------------------------------------------------------- encode ABI
def _parse_arg(type_name, raw):
    raw = raw.strip()
    if type_name == "address":
        if not (raw.lower().startswith("0x") and len(raw) == 42):
            raise Reject(f"Argumen address tidak valid: {raw}")
        return raw
    if type_name.startswith(("uint", "int")):
        return int(raw, 0)
    if type_name == "bool":
        return raw.lower() in ("true", "1", "yes")
    if type_name == "string":
        return raw
    if type_name == "bytes32":
        return bytes.fromhex(raw[2:] if raw.startswith("0x") else raw)
    raise Reject(f"Tipe ABI belum didukung encode sederhana ini: {type_name}")


def encode_call(signature, args):
    """Encode panggilan fungsi sederhana, mis. transfer(address,uint256).

    Mengembalikan data hex 0x... (selector 4 byte + argumen ABI).
    """
    from eth_abi import encode as abi_encode
    from eth_utils import keccak

    sig = signature.strip()
    if "(" not in sig or not sig.endswith(")"):
        raise Reject(f"Signature tidak valid: {signature}")
    inner = sig[sig.index("(") + 1:-1].strip()
    types = [t.strip() for t in inner.split(",")] if inner else []
    if len(types) != len(args):
        raise Reject(
            f"Signature butuh {len(types)} argumen, diberikan {len(args)}.")
    values = [_parse_arg(t, a) for t, a in zip(types, args)]
    selector = keccak(text=sig)[:4]
    body = abi_encode(types, values) if types else b""
    return "0x" + (selector + body).hex()


# ---------------------------------------------------------------- web3
def _web3(cfg):
    from web3 import Web3
    if not cfg["RPC_URL"]:
        raise Reject("RPC_URL kosong di .env.")
    w3 = Web3(Web3.HTTPProvider(cfg["RPC_URL"]))
    validate_chain(w3.eth.chain_id)
    return w3


def _sender(cfg, from_override=None):
    if cfg["PRIVATE_KEY"]:
        from eth_account import Account
        return Account.from_key(cfg["PRIVATE_KEY"]).address
    if from_override:
        return from_override
    raise Reject(
        "PRIVATE_KEY kosong dan --from/--address tidak diberikan. "
        "Isi .env sendiri atau pakai --address untuk cek read-only.")


# ---------------------------------------------------------------- perintah
def _checksum(address):
    from web3 import Web3
    return Web3.to_checksum_address(address)


def cmd_balance(cfg, args):
    w3 = _web3(cfg)
    address = _checksum(args.address or _sender(cfg))
    balance = w3.eth.get_balance(address)
    nonce = w3.eth.get_transaction_count(address)
    print(f"chain {CHAIN_ID} (GIWA Sepolia) · {address}")
    print(f"saldo : {balance / 10**18:.6f} test ETH")
    print(f"nonce : {nonce}")
    print(f"explorer: {EXPLORER}/address/{address}")
    return 0


def cmd_call(cfg, args):
    w3 = _web3(cfg)
    tx = {"to": _checksum(args.to), "data": args.data}
    if args.from_addr:
        tx["from"] = _checksum(args.from_addr)
    result = w3.eth.call(tx)
    print("0x" + result.hex())
    return 0


def cmd_encode(cfg, args):
    print(encode_call(args.signature, args.args))
    return 0


def cmd_send(cfg, args):
    validate_chain(cfg["CHAIN_ID"])
    validate_allowlist(args.to, cfg["ALLOWED_TO"])
    validate_value(args.value_eth, cfg["MAX_TX_VALUE_ETH"])
    validate_daily(args.value_eth, cfg["DAILY_LIMIT_ETH"])

    w3 = _web3(cfg)
    sender = _checksum(_sender(cfg, args.from_addr))
    value_wei = eth_to_wei(args.value_eth)
    tx = {
        "from": sender,
        "to": _checksum(args.to),
        "value": value_wei,
        "data": args.data or "0x",
        "chainId": CHAIN_ID,
    }

    # Simulasi dulu. Revert/gagal = berhenti, tidak broadcast.
    try:
        w3.eth.call(tx)
    except Exception as exc:  # noqa: BLE001 - tampilkan apa adanya
        raise Reject(f"Simulasi eth_call gagal, tidak broadcast: {exc}")
    gas = w3.eth.estimate_gas(tx)
    gas_price = w3.eth.gas_price
    fee_eth = gas * gas_price / 10 ** 18
    data_prefix = (args.data or "0x")[:18]

    print(f"GIWA Sepolia ({CHAIN_ID}) · {sender} · {args.to} · "
          f"{args.value_eth} test ETH · data {data_prefix}… · "
          f"estimasi fee ~{fee_eth:.8f} ETH (gas {gas})")

    if not args.live or cfg["DRY_RUN"]:
        print("DRY-RUN: simulasi lolos, transaksi TIDAK dikirim. "
              "Pakai --live (dan DRY_RUN=false) untuk kirim beneran.")
        return 0

    if not cfg["PRIVATE_KEY"]:
        raise Reject("PRIVATE_KEY kosong — tidak bisa tanda tangan live.")
    confirm = input('Ketik YA untuk broadcast transaksi testnet ini: ')
    if confirm.strip() != "YA":
        print("Dibatalkan.")
        return 1

    from eth_account import Account
    tx["nonce"] = w3.eth.get_transaction_count(sender)
    tx["gas"] = gas
    tx["gasPrice"] = gas_price
    signed = Account.sign_transaction(tx, cfg["PRIVATE_KEY"])
    try:
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    except Exception as exc:  # noqa: BLE001
        print(f"Broadcast error: {exc}")
        print("TIDAK retry otomatis. Cek explorer dulu sebelum coba lagi.")
        return 1
    record_daily(args.value_eth)
    print(f"Terkirim: {EXPLORER}/tx/{tx_hash.hex()}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="numen-auto-sign — transaksi testnet GIWA Sepolia "
                    "(dry-run default).")
    parser.add_argument("--env", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), ".env"))
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("balance", help="saldo test ETH + nonce")
    p.add_argument("--address", help="cek alamat ini (tanpa private key)")

    p = sub.add_parser("call", help="eth_call read-only")
    p.add_argument("--to", required=True)
    p.add_argument("--data", required=True, help="data hex 0x...")
    p.add_argument("--from", dest="from_addr")

    p = sub.add_parser("encode", help="encode fungsi ABI sederhana")
    p.add_argument("signature", help="mis. transfer(address,uint256)")
    p.add_argument("args", nargs="*", help="argumen sesuai signature")

    p = sub.add_parser("send", help="kirim tx (dry-run kecuali --live)")
    p.add_argument("--to", required=True)
    p.add_argument("--value-eth", default="0")
    p.add_argument("--data", default="0x")
    p.add_argument("--from", dest="from_addr",
                   help="alamat pengirim untuk dry-run tanpa private key")
    p.add_argument("--live", action="store_true",
                   help="broadcast beneran (tetap minta ketik YA)")

    args = parser.parse_args(argv)
    cfg = config.load_config(args.env)
    handlers = {"balance": cmd_balance, "call": cmd_call,
                "encode": cmd_encode, "send": cmd_send}
    try:
        return handlers[args.command](cfg, args)
    except Reject as exc:
        print(f"DITOLAK: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
