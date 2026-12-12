"""DEX / RPC execution service.

Clean interfaces with stubs so the bot runs out of the box. Wire these to live
RPC / DEX APIs (e.g. Jupiter for Solana, a DEX router for EVM) by implementing
the methods below. `get_balance` falls back cleanly when no RPC is configured.
"""
from trading_bot.config import Config

CHAIN_CURRENCY = {"solana": "SOL", "evm": "ETH"}


class DexService:
    def __init__(self, config: Config):
        self.solana_rpc_url = config.solana_rpc_url
        self.evm_rpc_url = config.evm_rpc_url

    # --- balance ----------------------------------------------------------
    async def get_balance(self, chain: str, address: str) -> str:
        """Return a human-readable balance string.

        Falls back to '0 SOL'/'0 ETH' when no RPC is configured or on error.
        """
        rpc_url = self.solana_rpc_url if chain == "solana" else self.evm_rpc_url
        currency = CHAIN_CURRENCY[chain]
        if not rpc_url:
            return f"0 {currency}"
        # TODO: call RPC (getBalance for Solana, eth_getBalance for EVM) here.
        # Wrap in try/except and fall back to "0 {currency}" on failure.
        return f"0 {currency}"

    # --- execution --------------------------------------------------------
    async def execute_buy(self, chain: str, mint: str, amount: float, wallet: dict) -> dict:
        """Buy `amount` of `mint` on `chain` using `wallet`.

        Stub returns a simulated success. Replace with a real swap call.
        """
        return {
            "ok": True,
            "chain": chain,
            "mint": mint,
            "amount": amount,
            "wallet": wallet["address"],
            "tx": "simulated",
        }

    async def execute_sell(self, chain: str, token: str, percent: float, wallet: dict) -> dict:
        """Sell `percent`% of `token` position on `chain` using `wallet`."""
        return {
            "ok": True,
            "chain": chain,
            "token": token,
            "percent": percent,
            "wallet": wallet["address"],
            "tx": "simulated",
        }
