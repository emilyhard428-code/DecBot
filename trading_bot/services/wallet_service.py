"""Wallet/key utilities with real derivation and encrypted storage.

Uses solders for Solana, eth_account for EVM, and mnemonic for BIP39 handling.
Private keys are encrypted at rest using Fernet (AES-128).
"""
import base64
import hashlib
import os
import re
from typing import Optional

from cryptography.fernet import Fernet
from eth_account import Account

# Enable HD wallet features (required for mnemonic derivation)
Account.enable_unaudited_hdwallet_features()
from mnemonic import Mnemonic
from solders.keypair import Keypair
from solders.pubkey import Pubkey

from trading_bot.config import load_config

# ---------------------------------------------------------------------------
# Encryption setup
# ---------------------------------------------------------------------------
config = load_config()

# Fernet key for encrypting private keys (32 url-safe base64 bytes)
# Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
ENCRYPTION_KEY = os.getenv("WALLET_ENCRYPTION_KEY", "").strip()
if not ENCRYPTION_KEY:
    # Generate a deterministic key from bot token for development (NOT secure for production!)
    ENCRYPTION_KEY = base64.urlsafe_b64encode(hashlib.sha256(config.bot_token.encode()).digest()).decode()

_fernet = Fernet(ENCRYPTION_KEY.encode())


def _encrypt(data: str) -> str:
    """Encrypt a string (private key/seed phrase)."""
    return _fernet.encrypt(data.encode()).decode()


def _decrypt(token: str) -> str:
    """Decrypt a string."""
    return _fernet.decrypt(token.encode()).decode()


# ---------------------------------------------------------------------------
# Validation regexes
# ---------------------------------------------------------------------------
SOLANA_ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
EVM_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
HEX_KEY_RE = re.compile(r"^[0-9a-fA-F]{64}$")
BASE58_KEY_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{43,88}$")
MNEMONIC_RE = re.compile(r"^(\w+\s+){11}\w+$")  # 12 words

# BIP39 mnemonic validator
_mnemo = Mnemonic("english")


# ---------------------------------------------------------------------------
# Address derivation (REAL - not mock)
# ---------------------------------------------------------------------------
def derive_address(chain: str, secret: str) -> str:
    """Derive a wallet address from a seed phrase / private key.

    Supports:
    - 12-word BIP39 mnemonic
    - Raw private key (hex for EVM, base58 for Solana)
    """
    normalized = secret.strip()

    # Try mnemonic first
    if MNEMONIC_RE.fullmatch(normalized) and _mnemo.check(normalized):
        return _derive_from_mnemonic(chain, normalized)

    # Try hex private key (EVM)
    if chain == "evm" and HEX_KEY_RE.fullmatch(normalized):
        account = Account.from_key(normalized)
        return account.address

    # Try base58 private key (Solana)
    if chain == "solana" and BASE58_KEY_RE.fullmatch(normalized):
        keypair = Keypair.from_base58_string(normalized)
        return str(keypair.pubkey())

    raise ValueError(f"Invalid secret format for {chain}")


def _derive_from_mnemonic(chain: str, mnemonic_phrase: str) -> str:
    """Derive address from BIP39 mnemonic."""
    # Generate seed from mnemonic
    seed = _mnemo.to_seed(mnemonic_phrase, passphrase="")

    if chain == "solana":
        # Solana uses first 32 bytes of seed as private key
        keypair = Keypair.from_seed(seed[:32])
        return str(keypair.pubkey())
    else:
        # EVM uses BIP44 path m/44/60/0/0/0
        # eth_account supports mnemonic derivation
        account = Account.from_mnemonic(mnemonic_phrase, account_path="m/44\'/60\'/0\'/0/0")
        return account.address


def derive_keypair(chain: str, secret: str):
    """Derive the actual keypair/account object for signing transactions."""
    normalized = secret.strip()

    if MNEMONIC_RE.fullmatch(normalized) and _mnemo.check(normalized):
        return _derive_keypair_from_mnemonic(chain, normalized)

    if chain == "evm" and HEX_KEY_RE.fullmatch(normalized):
        return Account.from_key(normalized)

    if chain == "solana" and BASE58_KEY_RE.fullmatch(normalized):
        return Keypair.from_base58_string(normalized)

    raise ValueError(f"Invalid secret format for {chain}")


def _derive_keypair_from_mnemonic(chain: str, mnemonic_phrase: str):
    seed = _mnemo.to_seed(mnemonic_phrase, passphrase="")

    if chain == "solana":
        keypair = Keypair.from_seed(seed[:32])
        return keypair
    else:
        account = Account.from_mnemonic(mnemonic_phrase, account_path="m/44\'/60\'/0\'/0/0")
        return account


# ---------------------------------------------------------------------------
# Secret / Address validation
# ---------------------------------------------------------------------------
def validate_secret(secret: str) -> bool:
    """Accept a 12-word recovery phrase or a private key (hex / base58)."""
    s = secret.strip()
    if not s:
        return False
    if MNEMONIC_RE.fullmatch(s) and _mnemo.check(s):
        return True
    if HEX_KEY_RE.fullmatch(s) or BASE58_KEY_RE.fullmatch(s):
        return True
    return False


def validate_address(chain: str, address: str) -> bool:
    a = address.strip()
    if chain == "solana":
        return bool(SOLANA_ADDRESS_RE.fullmatch(a))
    return bool(EVM_ADDRESS_RE.fullmatch(a))


# ---------------------------------------------------------------------------
# Encrypted storage helpers
# ---------------------------------------------------------------------------
def encrypt_private_key(private_key: str) -> str:
    """Encrypt a private key for database storage."""
    return _encrypt(private_key)


def decrypt_private_key(encrypted: str) -> str:
    """Decrypt a private key from database."""
    return _decrypt(encrypted)


def get_private_key_for_chain(chain: str, encrypted_secret: str) -> str:
    """Extract and decrypt the private key for signing."""
    # The encrypted_secret is the full encrypted mnemonic/private key
    decrypted = decrypt_private_key(encrypted_secret)
    keypair = derive_keypair(chain, decrypted)
    
    if chain == "solana":
        return base64.b64encode(bytes(keypair)).decode()  # Return as base64 for solders
    else:
        return keypair.key.hex()  # Return hex for eth_account
