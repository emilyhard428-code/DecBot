"""Wallet/key utilities.

Address derivation is intentionally pluggable. By default we produce a
deterministic, realistic-looking address (base58 for Solana, hex for EVM) from
a hash of the secret so the bot runs out of the box. To go live, replace
`derive_address` with real derivation, e.g. `solders`/`base58` for Solana and
`eth_account` for EVM.
"""
import hashlib
import re

BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

SOLANA_ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
EVM_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
HEX_KEY_RE = re.compile(r"^[0-9a-fA-F]{64}$")
BASE58_KEY_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{43,88}$")


def _base58_encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    encoded = ""
    while n > 0:
        n, rem = divmod(n, 58)
        encoded = BASE58_ALPHABET[rem] + encoded
    pad = 0
    for byte in data:
        if byte == 0:
            pad += 1
        else:
            break
    return "1" * pad + encoded


def derive_address(chain: str, secret: str) -> str:
    """Derive a wallet address from a seed phrase / private key.

    NOTE: deterministic mock for offline demo. Replace with real derivation
    (solders / eth_account) for production.
    """
    normalized = secret.strip()
    if chain == "solana":
        # Solana addresses are 32-byte public keys, base58-encoded.
        digest = hashlib.sha256(normalized.encode()).digest()
        return _base58_encode(digest)
    # EVM addresses are 20-byte, hex with 0x prefix.
    digest = hashlib.sha3_256(normalized.encode()).hexdigest()
    return "0x" + digest[:40]


def validate_secret(secret: str) -> bool:
    """Accept a 12-word recovery phrase or a private key (hex / base58)."""
    s = secret.strip()
    if not s:
        return False
    words = s.split()
    if len(words) == 12:
        return True
    if HEX_KEY_RE.fullmatch(s) or BASE58_KEY_RE.fullmatch(s):
        return True
    return False


def validate_address(chain: str, address: str) -> bool:
    a = address.strip()
    if chain == "solana":
        return bool(SOLANA_ADDRESS_RE.fullmatch(a))
    return bool(EVM_ADDRESS_RE.fullmatch(a))
