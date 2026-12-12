"""Analytics aggregations for the admin panel."""
import trading_bot.storage.database as dbmod


async def dashboard_stats() -> dict:
    d1 = await dbmod.db.trade_stats(24)
    return {
        "total_users": await dbmod.db.count_users(),
        "active_24h": await dbmod.db.count_active_users(24),
        "vol_sol": await dbmod.db.chain_volume("solana", 24),
        "vol_eth": await dbmod.db.chain_volume("evm", 24),
        "fees_24h": d1["fees"],
    }


async def user_stats() -> dict:
    return {
        "total_users": await dbmod.db.count_users(),
        "wallets": await dbmod.db.count_wallets(),
        "banned": await dbmod.db.count_banned(),
    }


async def analytics() -> dict:
    return {
        "d1": await dbmod.db.trade_stats(24),
        "d7": await dbmod.db.trade_stats(24 * 7),
        "all": await dbmod.db.trade_stats(None),
    }


async def top_tokens(hours: int = 24, limit: int = 3) -> list:
    return await dbmod.db.top_tokens(hours, limit)


async def fee_totals() -> dict:
    return {
        "sol": await dbmod.db.total_fees("solana"),
        "eth": await dbmod.db.total_fees("evm"),
    }


async def security_stats() -> dict:
    return {
        "failed": await dbmod.db.count_failed_tx(24),
        "rate_limits": await dbmod.db.count_security_events("rate_limit", 24),
        "audit": await dbmod.db.list_audit_logs(5),
    }


async def csv_report() -> str:
    """Build a CSV export of every recorded trade."""
    lines = ["chain,side,token,amount,volume,fee,status,created_at"]
    cur = await dbmod.db._conn.execute(
        "SELECT chain, side, token, amount, volume, fee, status, created_at FROM trades "
        "ORDER BY id"
    )
    rows = await cur.fetchall()
    for r in rows:
        token = (r["token"] or "").replace(",", " ")
        lines.append(
            "trade,{chain},{side},{token},{amount},{vol},{fee},{status},{ts}".format(
                chain=r["chain"], side=r["side"], token=token,
                amount=r["amount"], vol=r["volume"], fee=r["fee"],
                status=r["status"], ts=r["created_at"],
            )
        )
    return "\n".join(lines)
