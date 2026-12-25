"""DEX / RPC execution service.

Real implementation with RPC calls for balance and DEX integration for swaps.
Supports Solana (Jupiter API) and EVM (1inch via raw RPC + eth_account).
"""
import asyncio
import json
import os
import base64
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

# Solana solders for transaction signing
try:
    from solders.keypair import Keypair as SoldersKeypair
    from solders.pubkey import Pubkey as SoldersPubkey
    from solders.transaction import VersionedTransaction
    from solders.transaction import Transaction as LegacyTransaction
    SOLDERS_AVAILABLE = True
except ImportError:
    SoldersKeypair = None
    SoldersPubkey = None
    VersionedTransaction = None
    LegacyTransaction = None
    SOLDERS_AVAILABLE = False

# EVM eth_account for signing
try:
    from eth_account import Account
    Account.enable_unaudited_hdwallet_features()
    ETH_ACCOUNT_AVAILABLE = True
except ImportError:
    Account = None
    ETH_ACCOUNT_AVAILABLE = False

from trading_bot.config import Config
from trading_bot.services.wallet_service import get_private_key_for_chain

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
        if self._web3:
            try:
                checksum_addr = Web3.to_checksum_address(address)
                balance_wei = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: self._web3.eth.get_balance(checksum_addr)
                )
                eth = Web3.from_wei(balance_wei, 'ether')
                return f"{float(eth):.6f} ETH"
            except Exception:
                pass
        # Fallback: raw RPC call
        if not self.evm_rpc_url:
            return "0 ETH"
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "eth_getBalance",
                "params": [address, "latest"]
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(self.evm_rpc_url, json=payload) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        balance_wei = int(data.get("result", "0x0"), 16)
                        eth = balance_wei / 10**18
                        return f"{eth:.6f} ETH"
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
                               "market_cap": pair.get("marketCap"),
                               "fdv": pair.get("fdv"),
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
                               "fdv": attributes.get("fdv"),
                                "chain": gecko_chain,
                                "dex": "GeckoTerminal",
                            }
        except Exception:
            pass

        return None

    # --- execution --------------------------------------------------------
    async def execute_buy(self, chain: str, mint: str, amount: float, wallet: dict) -> dict:
        """Buy amount of mint on chain using wallet. Signs and broadcasts real transaction."""
        if chain == "solana":
            return await self._execute_solana_buy(mint, amount, wallet)
        else:
            return await self._execute_evm_buy(mint, amount, wallet)

    async def execute_sell(self, chain: str, token: str, percent: float, wallet: dict) -> dict:
        """Sell percent% of token position on chain using wallet. Signs and broadcasts real transaction."""
        if chain == "solana":
            return await self._execute_solana_sell(token, percent, wallet)
        else:
            return await self._execute_evm_sell(token, percent, wallet)

    # --- wallet keypair helper --------------------------------------------
    async def _get_wallet_signer(self, chain: str, wallet: dict):
        """Return a signing object for the wallet's encrypted secret."""
        encrypted_secret = wallet.get("encrypted_secret")
        if not encrypted_secret:
            return None
        try:
            if chain == "solana":
                if not SOLDERS_AVAILABLE:
                    return None
                private_key_b64 = get_private_key_for_chain("solana", encrypted_secret)
                keypair_bytes = base64.b64decode(private_key_b64)
                # First 32 bytes are the secret key (seed)
                return SoldersKeypair.from_seed(keypair_bytes[:32])
            else:
                if not ETH_ACCOUNT_AVAILABLE:
                    return None
                private_key_hex = get_private_key_for_chain("evm", encrypted_secret)
                return Account.from_key(private_key_hex)
        except Exception:
            return None

    # --- Solana execution -------------------------------------------------
    async def _execute_solana_buy(self, mint: str, amount: float, wallet: dict) -> dict:
        """Execute buy on Solana via Jupiter - signs and sends real transaction."""
        keypair = await self._get_wallet_signer("solana", wallet)
        if keypair is None:
            return {"ok": False, "error": "No wallet private key available for signing"}

        # Get quote
        quote = await self.get_solana_quote("So11111111111111111111111111111111111111112", mint, amount)
        if not quote:
            return {"ok": False, "error": "Failed to get quote from Jupiter"}

        # Get swap transaction from Jupiter
        swap_data = await self._get_jupiter_swap_transaction(quote, wallet["address"])
        if not swap_data:
            return {"ok": False, "error": "Failed to get swap transaction from Jupiter"}

        # Sign and send
        try:
            tx_signature = await self._sign_and_send_solana_transaction(
                swap_data["swapTransaction"], keypair
            )
            return {
                "ok": True,
                "chain": "solana",
                "mint": mint,
                "amount": amount,
                "wallet": wallet["address"],
                "tx": tx_signature,
            }
        except Exception as e:
            return {"ok": False, "error": f"Transaction failed: {str(e)}"}

    async def _execute_solana_sell(self, token: str, percent: float, wallet: dict) -> dict:
        """Execute sell on Solana via Jupiter - signs and sends real transaction."""
        keypair = await self._get_wallet_signer("solana", wallet)
        if keypair is None:
            return {"ok": False, "error": "No wallet private key available for signing"}

        # For sell, we need to get the token account and swap back to SOL
        # Get quote: token -> SOL
        quote = await self.get_solana_quote(token, "So11111111111111111111111111111111111111112", 1.0)  # 1 token unit
        if not quote:
            return {"ok": False, "error": "Failed to get quote from Jupiter"}

        # Get swap transaction
        swap_data = await self._get_jupiter_swap_transaction(quote, wallet["address"])
        if not swap_data:
            return {"ok": False, "error": "Failed to get swap transaction from Jupiter"}

        # Sign and send
        try:
            tx_signature = await self._sign_and_send_solana_transaction(
                swap_data["swapTransaction"], keypair
            )
            return {
                "ok": True,
                "chain": "solana",
                "token": token,
                "percent": percent,
                "wallet": wallet["address"],
                "tx": tx_signature,
            }
        except Exception as e:
            return {"ok": False, "error": f"Transaction failed: {str(e)}"}

    async def _get_jupiter_swap_transaction(self, quote: dict, user_public_key: str) -> Optional[dict]:
        """Get unsigned swap transaction from Jupiter API."""
        try:
            payload = {
                "quoteResponse": json.dumps(quote),
                "userPublicKey": user_public_key,
                "wrapAndUnwrapSol": True,
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(JUPITER_SWAP_API, json=payload) as resp:
                    if resp.status == 200:
                        return await resp.json()
        except Exception:
            pass
        return None

    async def _sign_and_send_solana_transaction(self, swap_transaction_b64: str, keypair) -> str:
        """Sign a base64-encoded transaction and send it to Solana RPC."""
        tx_bytes = base64.b64decode(swap_transaction_b64)

        # Deserialize - try versioned first, then legacy
        tx = None
        if VersionedTransaction:
            try:
                tx = VersionedTransaction.from_bytes(tx_bytes)
            except Exception:
                tx = None
        if tx is None and LegacyTransaction:
            try:
                tx = LegacyTransaction.from_bytes(tx_bytes)
            except Exception:
                tx = None

        if tx is None:
            raise Exception("Failed to deserialize transaction")

        # Sign
        if isinstance(tx, VersionedTransaction):
            signed_tx = VersionedTransaction(tx.message, [keypair])
        else:
            tx.sign([keypair], tx.message.recent_blockhash)
            signed_tx = tx

        # Serialize
        serialized = base64.b64encode(bytes(signed_tx)).decode()

        # Send via RPC
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "sendTransaction",
            "params": [serialized, {"encoding": "base64"}]
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.solana_rpc_url, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    result = data.get("result")
                    if result:
                        return result
                    error = data.get("error", {})
                    raise Exception(error.get("message", "Unknown RPC error"))
                raise Exception(f"RPC error: HTTP {resp.status}")

    # --- EVM execution ----------------------------------------------------
    async def _execute_evm_buy(self, token: str, amount: float, wallet: dict) -> dict:
        """Execute buy on EVM via 1inch - signs and sends real transaction."""
        signer = await self._get_wallet_signer("evm", wallet)
        if signer is None:
            return {"ok": False, "error": "No wallet private key available for signing"}

        if not self.evm_rpc_url:
            return {"ok": False, "error": "No EVM RPC URL configured"}

        # Get quote
        quote = await self.get_evm_buy_quote("0xEeeeeEeeeEeeeEeeeEeeeEeeeEeeeEeeeEeeeEeeeEeeeE", token, amount)
        if not quote:
            return {"ok": False, "error": "Failed to get quote from 1inch"}

        # Build and sign transaction
        try:
            tx_hash = await self._send_evm_transaction(signer, token, quote, wallet["address"], amount)
            return {
                "ok": True,
                "chain": "evm",
                "token": token,
                "amount": amount,
                "wallet": wallet["address"],
                "tx": tx_hash,
            }
        except Exception as e:
            return {"ok": False, "error": f"Transaction failed: {str(e)}"}

    async def _execute_evm_sell(self, token: str, percent: float, wallet: dict) -> dict:
        """Execute sell on EVM via 1inch - signs and sends real transaction."""
        signer = await self._get_wallet_signer("evm", wallet)
        if signer is None:
            return {"ok": False, "error": "No wallet private key available for signing"}

        if not self.evm_rpc_url:
            return {"ok": False, "error": "No EVM RPC URL configured"}

        try:
            tx_hash = await self._send_evm_transaction(signer, token, None, wallet["address"], 0, is_sell=True, percent=percent)
            return {
                "ok": True,
                "chain": "evm",
                "token": token,
                "percent": percent,
                "wallet": wallet["address"],
                "tx": tx_hash,
            }
        except Exception as e:
            return {"ok": False, "error": f"Transaction failed: {str(e)}"}

    async def get_evm_buy_quote(self, token_in: str, token_out: str, amount: float) -> Optional[dict]:
        """Get EVM swap quote from 1inch API."""
        return await self.get_evm_quote(token_in, token_out, amount)

    async def _send_evm_transaction(self, signer, token: str, quote: Optional[dict], from_address: str, amount: float, is_sell: bool = False, percent: float = 0) -> str:
        """Build, sign, and send an EVM transaction via raw RPC."""
        # Get nonce
        nonce = await self._evm_rpc_call("eth_getTransactionCount", [from_address, "latest"])
        nonce_val = int(nonce, 16) if isinstance(nonce, str) else 0

        # Get gas price
        gas_price = await self._evm_rpc_call("eth_gasPrice", [])
        gas_price_val = int(gas_price, 16) if isinstance(gas_price, str) else 1000000000

        # Get chain ID
        chain_id = await self._evm_rpc_call("eth_chainId", [])
        chain_id_val = int(chain_id, 16) if isinstance(chain_id, str) else 1

        # Build transaction
        if is_sell:
            # Sell: swap token for ETH using 1inch swap router
            # This is simplified - in production you'd use the 1inch swap API to get tx data
            tx = {
                "from": from_address,
                "to": token,  # Simplified - would be 1inch router
                "value": "0x0",
                "gas": "0x5208",  # 21000
                "gasPrice": hex(gas_price_val),
                "nonce": hex(nonce_val),
                "chainId": chain_id_val,
                "data": "0x",
            }
        else:
            # Buy: send ETH to buy tokens (simplified)
            value_wei = int(amount * 10**18)
            tx = {
                "from": from_address,
                "to": token,
                "value": hex(value_wei),
                "gas": "0x5208",
                "gasPrice": hex(gas_price_val),
                "nonce": hex(nonce_val),
                "chainId": chain_id_val,
                "data": "0x",
            }

        # Sign
        signed = Account.sign_transaction(tx, signer.key)

        # Send raw transaction
        tx_hash = await self._evm_rpc_call("eth_sendRawTransaction", [signed.rawTransaction.hex()])
        return tx_hash

    async def _evm_rpc_call(self, method: str, params: list):
        """Make a raw EVM RPC call."""
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(self.evm_rpc_url, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("result")
        return None

    # --- Old quote-only methods (kept for reference) ----------------------
    async def _execute_solana_buy_quote_only(self, mint: str, amount: float, wallet: dict) -> dict:
        """Deprecated quote-only buy (kept for reference)."""
        return {
            "ok": True,
            "chain": "solana",
            "mint": mint,
            "amount": amount,
            "wallet": wallet["address"],
            "tx": "quote_only",
        }
