# numen-auto-sign

Alat tanda tangan transaksi **testnet** buat garapan Numen
(testnet.numen.cash) di **GIWA Sepolia** — chain `91342`,
RPC `https://sepolia-rpc.giwa.io`, explorer https://sepolia-explorer.giwa.io.

## Peringatan dulu bang

- Ini **testnet saja**. Chain dikunci ke 91342, chain lain ditolak otomatis.
  Test ETH nggak punya nilai, tapi perlakukan kuncinya tetap kayak kunci asli.
- **Jangan pernah paste private key ke chat, repo, screenshot, atau ke siapa
  pun.** Isi sendiri langsung di file `.env` lokal. Muse nggak pernah
  melihat/menyimpan nilainya.
- Default-nya **dry-run**: simulasi + ringkasan saja, transaksi tidak dikirim.
  Live butuh tiga hal sekaligus: `DRY_RUN=false` di `.env`, flag `--live`,
  dan ketik `YA` di prompt.
- Tujuan transaksi harus ada di allowlist `ALLOWED_TO`. Kosong = tolak semua.
  Isi hanya alamat kontrak Numen yang sudah diverifikasi dari situs
  resmi/explorer.
- Nilai dibatasi: maks 0,01 test ETH per tx, 0,05 per hari (bisa diubah di
  `.env`, tapi jangan gede-gede).
- Simulasi `eth_call` jalan dulu sebelum broadcast. Revert = berhenti.
  Error RPC setelah broadcast = **tidak retry otomatis**, cek explorer dulu.

## Setup

```bash
python3 -m venv ~/.venvs/numen-auto-sign
~/.venvs/numen-auto-sign/bin/pip install -r requirements.txt
cp .env.example .env   # lalu ISI SENDIRI, terutama PRIVATE_KEY + ALLOWED_TO
chmod 600 .env
```

## Perintah

Semua perintah dijalankan dari folder ini pakai venv-nya:

```bash
cd ~/workspace/numen-auto-sign
PY=~/.venvs/numen-auto-sign/bin/python
```

### Cek saldo + nonce

```bash
$PY numen_sign.py balance                     # dari PRIVATE_KEY di .env
$PY numen_sign.py balance --address 0x...     # read-only, tanpa kunci
```

### Encode panggilan fungsi

```bash
$PY numen_sign.py encode "transfer(address,uint256)" 0xPenerima 1000
$PY numen_sign.py encode "balanceOf(address)" 0xAlamat
```

### eth_call read-only

```bash
$PY numen_sign.py call --to 0xKontrak --data 0x70a08231...
```

### Kirim transaksi

Dry-run dulu (default, tidak broadcast):

```bash
$PY numen_sign.py send --to 0xKontrakDiAllowlist --value-eth 0 --data 0x...
```

Keluar ringkasan satu baris: chain · from · to · value · data · estimasi fee.
Kalau sudah yakin, baru live:

```bash
# pastikan DRY_RUN=false di .env
$PY numen_sign.py send --to 0xKontrakDiAllowlist --value-eth 0 --data 0x... --live
# lalu ketik YA di prompt
```

## Test

```bash
~/.venvs/numen-auto-sign/bin/python -m unittest discover -s tests -v
```

## Yang masih kurang

- `ALLOWED_TO` masih kosong — alamat kontrak Numen (launchpad/factory)
  menyusul setelah diverifikasi dari testnet.numen.cash + explorer.
  Selama kosong, perintah `send` menolak semua tujuan. Itu memang disengaja.
- Repo ini lokal saja, tidak dipublish ke GitHub.
