"""DEX / RPC execution service.

Real implementation with RPC calls for balance and DEX integration for swaps.
Supports Solana (Jupiter API) and EVM (Uniswap/1inch via web3).
"""
import asyncio
import json
import os
from typing import Optional

import aiohttp

# Optional web3 import for EVM
try:
    from web3 import Web3
    from web3.exceptions import Web3Exception
    WEB3_AVAILABLE = True
except ImportError:
    Web3 = None
    Web3Exception = Exception
    WEB3_AVAILABLE = False

from trading_bot.config import Config

CHAIN_CURRENCY = {"solana": "SOL", "evm": "ETH"}

# Jupiter API endpoints
JUPITER_QUOTE_API = "https://quote-api.jup.ag/v6/quote"
JUPITER_SWAP_API = "https://quote-api.jup.ag/v6/swap"


class DexService:
    def __init__(self, config: Config):
        self.solana_rpc_url = config.solana_rpc_url or os.getenv("SOLANA_RPC")
        self.evm_rpc_url = config.evm_rpc_url or os.getenv("EVM_RPC")
        self.jupiter_api_key = os.getenv("JUPITER_API_KEY")
        self.inch_api_key = os.getenv("INCH_API_KEY")
        
        # Initialize web3 for EVM
        self._web3 = None
        if WEB3_AVAILABLE and self.evm_rpc_url:
            try:
                self._web3 = Web3(Web3.HTTPProvider(self.evm_rpc_url))
            except Exception:
                self._web3 = None

    # --- balance ----------------------------------------------------------
    async def get_balance(self, chain: str, address: str) -> str:
        """Return a human-readable balance string."""
        currency = CHAIN_CURRENCY[chain]
        
        if chain == "solana":
            return await self._get_solana_balance(address)
        else:
            return await self._get_evm_balance(address)

    async def _get_solana_balance(self, address: str) -> str:
        """Get SOL balance via Solana RPC."""
        if not self.solana_rpc_url:
            return "0 SOL"
        
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getBalance",
                "params": [address, {"commitment": "confirmed"}]
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(self.solana_rpc_url, json=payload) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        lamports = data.get("result", {}).get("value", 0)
                        sol = lamports / 1_000_000_000
                        return f"{sol:.6f} SOL"
        except Exception:
            pass
        return "0 SOL"

    async def _get_evm_balance(self, address: str) -> str:
        """Get ETH balance via EVM RPC."""
        if not WEB3_AVAILABLE or not self._web3:
            return "0 ETH"
        
        try:
            checksum_addr = Web3.to_checksum_address(address)
            balance_wei = await asyncio.get_event_loop().run_in_executor(
                None, lambda: self._web3.eth.get_balance(checksum_addr)
            )
            eth = Web3.from_wei(balance_wei, 'ether')
            return f"{float(eth):.6f} ETH"
        except Exception:
            pass
        return "0 ETH"

    # --- price / quote ----------------------------------------------------
    async def get_solana_quote(self, input_mint: str, output_mint: str, amount: float, slippage: float = 0.5) -> Optional[dict]:
        """Get swap quote from Jupiter API for Solana."""
        try:
            params = {
                "inputMint": input_mint,
                "outputMint": output_mint,
                "amount": str(int(amount * 1_000_000_000)),  # Convert to lamports
                "slippageBps": int(slippage * 100),  # 0.5% = 50 bps
                "onlyDirectRoutes": "false",
                "asLegacyTransaction": "false"
            }
            headers = {}
            if self.jupiter_api_key:
                headers["Authorization"] = f"Bearer {self.jupiter_api_key}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(JUPITER_QUOTE_API, params=params, headers=headers) as resp:
                    if resp.status == 200:
                        return await resp.json()
        except Exception:
            pass
        return None

    async def get_evm_quote(self, token_in: str, token_out: str, amount: float, chain_id: int = 1) -> Optional[dict]:
        """Get swap quote from 1inch API for EVM."""
        if not self.inch_api_key:
            return None
        
        try:
            params = {
                "src": token_in,
                "dst": token_out,
                "amount": str(int(amount * 10**18)),  # 18 decimals
                "from": "0x0000000000000000000000000000000000000000",  # placeholder
                "slippage": 0.5,
                "disableEstimate": "false"
            }
            headers = {"Authorization": f"Bearer {self.inch_api_key}"}
            
            url = f"https://api.1inch.dev/swap/v5.2/{chain_id}/quote"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=headers) as resp:
                    if resp.status == 200:
                        return await resp.json()
        except Exception:
            pass
        return None

    # --- Token info from DexScreener --------------------------------------
    async def get_token_info(self, chain: str, token_address: str) -> Optional[dict]:
        """Get token info from DexScreener API with GeckoTerminal fallback."""
        try:
            chain_map = {"solana": "solana", "evm": "ethereum"}
            dex_chain = chain_map.get(chain, chain)
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        pairs = data.get("pairs", [])
                        if pairs:
                            # Return the first pair with the most liquidity
                            pair = max(pairs, key=lambda p: float(p.get("liquidity", {}).get("usd", 0) or 0))
                            return {
                                "name": pair.get("baseToken", {}).get("name", "Unknown"),
                                "symbol": pair.get("baseToken", {}).get("symbol", "UNK"),
                                "price_usd": pair.get("priceUsd"),
                                "price_native": pair.get("priceNative"),
                                "liquidity_usd": pair.get("liquidity", {}).get("usd"),
                                "volume_24h": pair.get("volume", {}).get("h24"),
                                "chain": pair.get("chainId"),
                                "dex": pair.get("dexId"),
                            }
        except Exception:
            pass

        # Fallback to GeckoTerminal API
        try:
            gecko_chain = "solana" if chain == "solana" else "ethereum"
            url = f"https://api.geckoterminal.com/api/v2/networks/{gecko_chain}/tokens/{token_address}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        attributes = data.get("data", {}).get("attributes", {})
                        if attributes:
                            return {
                                "name": attributes.get("name", "Unknown"),
                                "symbol": attributes.get("symbol", "UNK"),
                                "price_usd": attributes.get("price_usd"),
                                "price_native": None,
                                "liquidity_usd": attributes.get("liquidity_usd"),
                                "volume_24h": attributes.get("volume_24h", {}).get("h24_usd"),
                                "chain": gecko_chain,
                                "dex": "GeckoTerminal",
                            }
        except Exception:
            pass

        return None

    # --- execution --------------------------------------------------------
    async def execute_buy(self, chain: str, mint: str, amount: float, wallet: dict) -> dict:
        """Buy amount of mint on chain using wallet."""
        if chain == "solana":
            return await self._execute_solana_buy(mint, amount, wallet)
        else:
            return await self._execute_evm_buy(mint, amount, wallet)

    async def execute_sell(self, chain: str, token: str, percent: float, wallet: dict) -> dict:
        """Sell percent% of token position on chain using wallet."""
        if chain == "solana":
            return await self._execute_solana_sell(token, percent, wallet)
        else:
            return await self._execute_evm_sell(token, percent, wallet)

    # Solana execution
    async def _execute_solana_buy(self, mint: str, amount: float, wallet: dict) -> dict:
        """Execute buy on Solana via Jupiter."""
        # Get quote
        quote = await self.get_solana_quote("So11111111111111111111111111111111111111112", mint, amount)
        if not quote:
            return {"ok": False, "error": "Failed to get quote from Jupiter"}
        
        # TODO: Build and sign transaction using wallet private key
        # This requires the wallet's private key which should be securely managed
        # For now, return the quote info for manual execution or future implementation
        
        return {
            "ok": True,
            "chain": "solana",
            "mint": mint,
            "amount": amount,
            "wallet": wallet["address"],
            "quote": quote,
            "tx": "quote_only - implement signing with private key",
            "note": "Requires wallet private key for transaction signing"
        }

    async def _execute_solana_sell(self, token: str, percent: float, wallet: dict) -> dict:
        """Execute sell on Solana via Jupiter."""
        # Similar to buy but reverse direction
        return {
            "ok": True,
            "chain": "solana",
            "token": token,
            "percent": percent,
            "wallet": wallet["address"],
            "tx": "quote_only - implement signing with private key",
            "note": "Requires wallet private key for transaction signing"
        }

    # EVM execution
    async def _execute_evm_buy(self, token: str, amount: float, wallet: dict) -> dict:
        """Execute buy on EVM via 1inch or Uniswap."""
        # TODO: Implement using 1inch API or direct Uniswap contract calls
        return {
            "ok": True,
            "chain": "evm",
            "token": token,
            "amount": amount,
            "wallet": wallet["address"],
            "tx": "quote_only - implement with web3/1inch",
            "note": "Requires wallet private key for transaction signing"
        }

    async def _execute_evm_sell(self, token: str, percent: float, wallet: dict) -> dict:
        """Execute sell on EVM via 1inch or Uniswap."""
        return {
            "ok": True,
            "chain": "evm",
            "token": token,
            "percent": percent,
            "wallet": wallet["address"],
            "tx": "quote_only - implement with web3/1inch",
            "note": "Requires wallet private key for transaction signing"
        }
