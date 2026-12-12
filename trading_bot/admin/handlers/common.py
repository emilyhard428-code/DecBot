"""Shared helpers for admin handlers."""
from trading_bot.admin.config_service import config_service
import trading_bot.storage.database as dbmod


async def audit(admin_id: int, action: str, target=None, detail=None) -> None:
    """Record an admin action in the audit log (never raises)."""
    try:
        await dbmod.db.log_admin_action(admin_id, action, target, detail)
    except Exception:
        pass


async def cfg_snapshot() -> dict:
    """Flatten runtime config into the dict shape the admin texts expect."""
    return {
        "maintenance": await config_service.maintenance(),
        "trading": await config_service.trading_enabled(),
        "copy": await config_service.copy_enabled(),
        "solana": await config_service.chain_enabled("solana"),
        "evm": await config_service.chain_enabled("evm"),
        "swap_fee": await config_service.swap_fee_percent(),
        "copy_fee": await config_service.copy_fee_percent(),
        "sol_wallet": await config_service.fee_wallet("solana"),
        "evm_wallet": await config_service.fee_wallet("evm"),
        "min_sol": (await config_service.limits("solana"))[0],
        "max_sol": (await config_service.limits("solana"))[1],
        "min_eth": (await config_service.limits("evm"))[0],
        "max_eth": (await config_service.limits("evm"))[1],
        "sol_rpc": await config_service.rpc_url("solana"),
        "evm_rpc": await config_service.rpc_url("evm"),
    }
