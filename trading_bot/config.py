"""Environment configuration for the FOMO BOT.

Reads `.env` (via python-dotenv) plus the process environment, so it works
both when started through `start_dev_server` (which sources `.env`) and when
run directly.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"


@dataclass(frozen=True)
class Config:
    bot_token: str
    solana_rpc_url: str
    evm_rpc_url: str
    default_slippage: float
    default_priority_fee: float
    default_gas: float
    default_buy_amount: float
    admin_ids: frozenset


def _admin_ids() -> frozenset:
    """Parse a comma-separated list of admin Telegram user IDs."""
    raw = os.getenv("ADMIN_IDS", "").strip()
    ids = set()
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit():
            ids.add(int(part))
    return frozenset(ids)


def load_config() -> Config:
    load_dotenv(ENV_PATH)

    def _float(key: str, default: float) -> float:
        try:
            return float(os.getenv(key, "").strip() or default)
        except ValueError:
            return default

    return Config(
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        solana_rpc_url=os.getenv("SOLANA_RPC_URL", "").strip(),
        evm_rpc_url=os.getenv("EVM_RPC_URL", "").strip(),
        default_slippage=_float("DEFAULT_SLIPPAGE", 0.05),
        default_priority_fee=_float("DEFAULT_PRIORITY_FEE", 0.000005),
        default_gas=_float("DEFAULT_GAS", 0.001),
        default_buy_amount=_float("DEFAULT_BUY_AMOUNT", 0.1),
        admin_ids=_admin_ids(),
    )
