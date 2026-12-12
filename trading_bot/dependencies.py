"""Shared runtime dependencies (config + services)."""
from trading_bot.config import load_config
from trading_bot.services.dex_service import DexService

config = load_config()
dex = DexService(config)
