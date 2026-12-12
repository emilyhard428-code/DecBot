"""Admin authorization helpers.

An admin is anyone in the `ADMIN_IDS` env var OR in the `admins` table.
Roles: `super_admin` (full access, can manage admins) and `moderator`.
Env admins are treated as `super_admin`.
"""
from trading_bot.dependencies import config
import trading_bot.storage.database as dbmod

ROLE_SUPER = "super_admin"
ROLE_MODERATOR = "moderator"


def env_admin_ids() -> frozenset:
    return config.admin_ids


async def is_admin(user_id: int) -> bool:
    if user_id in env_admin_ids():
        return True
    row = await dbmod.db.get_admin(user_id)
    return row is not None


async def admin_role(user_id: int):
    """Return the role string, or None when the user is not an admin."""
    if user_id in env_admin_ids():
        return ROLE_SUPER
    row = await dbmod.db.get_admin(user_id)
    return row["role"] if row else None


async def is_super_admin(user_id: int) -> bool:
    return await admin_role(user_id) == ROLE_SUPER


async def all_admin_ids() -> set:
    """Every authorized admin id (env + database)."""
    ids = set(env_admin_ids())
    for row in await dbmod.db.list_admins():
        ids.add(int(row["user_id"]))
    return ids
