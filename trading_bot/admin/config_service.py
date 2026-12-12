"""Runtime bot configuration backed by the `bot_settings` table.

Values are cached in memory so hot paths (buy/sell/copy) never hit SQLite, and
`set()` refreshes the cache immediately so admin changes take effect without a
restart.
"""
from trading_bot.storage.database import db

# key -> (default, cast)
DEFAULTS = {
    "maintenance_mode": (False, bool),
    "trading_enabled": (True, bool),
    "copy_enabled": (True, bool),
    "solana_enabled": (True, bool),
    "evm_enabled": (True, bool),
    "swap_fee_percent": (1.0, float),
    "copy_fee_percent": (0.5, float),
    "solana_fee_wallet": ("", str),
    "evm_fee_wallet": ("", str),
    "min_trade_sol": (0.01, float),
    "max_trade_sol": (100.0, float),
    "min_trade_eth": (0.005, float),
    "max_trade_eth": (10.0, float),
    "solana_rpc_url": ("", str),
    "evm_rpc_url": ("", str),
}

_TRUE = {"1", "true", "yes", "on"}


def _cast(raw, cast):
    if raw is None:
        return None
    if cast is bool:
        return str(raw).strip().lower() in _TRUE
    try:
        return cast(raw)
    except (TypeError, ValueError):
        return None


class ConfigService:
    """Cached accessor over `bot_settings`."""

    def __init__(self):
        self._cache = {}

    async def reload(self) -> None:
        rows = await db.get_all_settings()
        cache = {}
        for key, (default, cast) in DEFAULTS.items():
            cache[key] = _cast(rows.get(key), cast)
            if cache[key] is None:
                cache[key] = default
        # keep any unknown keys too (forward compatible)
        for key, raw in rows.items():
            if key not in cache:
                cache[key] = raw
        self._cache = cache

    async def get(self, key: str):
        if key not in self._cache:
            await self.reload()
        return self._cache.get(key, DEFAULTS.get(key, (None, str))[0])

    async def set(self, key: str, value) -> None:
        await db.set_setting(key, value)
        cast = DEFAULTS.get(key, (None, str))[1]
        self._cache[key] = _cast(value, cast) if cast else value

    # --- typed helpers ----------------------------------------------------
    async def maintenance(self) -> bool:
        return bool(await self.get("maintenance_mode"))

    async def trading_enabled(self) -> bool:
        return bool(await self.get("trading_enabled"))

    async def copy_enabled(self) -> bool:
        return bool(await self.get("copy_enabled"))

    async def chain_enabled(self, chain: str) -> bool:
        key = "solana_enabled" if chain == "solana" else "evm_enabled"
        return bool(await self.get(key))

    async def swap_fee_percent(self) -> float:
        return float(await self.get("swap_fee_percent"))

    async def copy_fee_percent(self) -> float:
        return float(await self.get("copy_fee_percent"))

    async def fee_wallet(self, chain: str) -> str:
        key = "solana_fee_wallet" if chain == "solana" else "evm_fee_wallet"
        return str(await self.get(key) or "")

    async def limits(self, chain: str):
        if chain == "solana":
            return float(await self.get("min_trade_sol")), float(await self.get("max_trade_sol"))
        return float(await self.get("min_trade_eth")), float(await self.get("max_trade_eth"))

    async def rpc_url(self, chain: str) -> str:
        if chain == "solana":
            return str(await self.get("solana_rpc_url") or "")
        return str(await self.get("evm_rpc_url") or "")


config_service = ConfigService()


def mask_url(url: str) -> str:
    """Mask credentials in an RPC URL for safe display."""
    if not url:
        return "not set"
    if "://" in url:
        scheme, rest = url.split("://", 1)
        # hide user:pass@ and long key-ish path/query values
        if "@" in rest:
            rest = "***@" + rest.split("@", 1)[1]
        parts = rest.split("/", 1)
        host = parts[0]
        tail = parts[1] if len(parts) > 1 else ""
        if tail:
            if len(tail) > 10:
                tail = tail[:4] + "…" + tail[-2:]
            return f"{scheme}://{host}/{tail}"
        return f"{scheme}://{host}"
    return url[:4] + "…" + url[-2:] if len(url) > 8 else "***"