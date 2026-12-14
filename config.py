"""Muat konfigurasi numen-auto-sign dari file .env lokal.

File .env TIDAK PERNAH masuk repo dan TIDAK PERNAH diisi oleh Muse.
Pemilik wallet yang mengisinya sendiri (lihat .env.example).
Tool ini HANYA untuk testnet GIWA Sepolia (chain 91342).
"""
import os


def _parse_env_file(path):
    values = {}
    if not os.path.exists(path):
        return values
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def _as_bool(text, default=True):
    if text is None:
        return default
    return str(text).strip().lower() in ("1", "true", "yes", "on")


def _as_str_set(text):
    out = set()
    for part in str(text or "").split(","):
        part = part.strip().lower()
        if part:
            out.add(part)
    return out


# Chain testnet yang diizinkan. Sengaja dikunci satu: GIWA Sepolia.
ALLOWED_CHAIN_ID = 91342

DEFAULTS = {
    "DRY_RUN": "true",
    "CHAIN_ID": "91342",
    "RPC_URL": "https://sepolia-rpc.giwa.io",
    "MAX_TX_VALUE_ETH": "0.01",
    "DAILY_LIMIT_ETH": "0.05",
    "ALLOWED_TO": "",
}


def load_config(env_path=".env"):
    cfg = dict(DEFAULTS)
    cfg.update(_parse_env_file(env_path))
    for key in list(DEFAULTS) + ["PRIVATE_KEY"]:
        if key in os.environ:
            cfg[key] = os.environ[key]

    key = (cfg.get("PRIVATE_KEY") or "").strip()
    if key.lower().startswith("0x"):
        key = key[2:]
    if key and (
        len(key) != 64 or any(c not in "0123456789abcdefABCDEF" for c in key)
    ):
        raise ValueError("PRIVATE_KEY tidak valid (harus 64 karakter hex).")

    return {
        "PRIVATE_KEY": ("0x" + key) if key else "",
        "RPC_URL": (cfg.get("RPC_URL") or "").strip(),
        "CHAIN_ID": int(cfg.get("CHAIN_ID", "91342")),
        "DRY_RUN": _as_bool(cfg.get("DRY_RUN"), True),
        "MAX_TX_VALUE_ETH": float(cfg.get("MAX_TX_VALUE_ETH", "0.01")),
        "DAILY_LIMIT_ETH": float(cfg.get("DAILY_LIMIT_ETH", "0.05")),
        "ALLOWED_TO": _as_str_set(cfg.get("ALLOWED_TO", "")),
    }
