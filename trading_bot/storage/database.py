"""SQLite persistence via aiosqlite.

Single `db` instance is shared across handlers. It is opened on bot startup and
closed on shutdown.
"""
import os
from pathlib import Path

import aiosqlite

# Allow database path to be configured via environment variable (for Railway, etc.)
DB_PATH_ENV = os.getenv("DATABASE_PATH")
if DB_PATH_ENV:
    DEFAULT_DB_PATH = Path(DB_PATH_ENV)
else:
    DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent.parent / "fomo_bot.db"


class Database:
    def __init__(self, path=None):
        self.path = Path(path) if path else DEFAULT_DB_PATH
        self._conn = None

    async def connect(self) -> None:
        # Try the configured path first, then fall back to writable locations for Railway
        paths_to_try = [self.path]
        if not os.getenv("DATABASE_PATH"):
            paths_to_try.extend([
                Path("/data/fomo_bot.db"),
                Path("/tmp/fomo_bot.db"),
            ])
        
        last_error = None
        for db_path in paths_to_try:
            try:
                db_path.parent.mkdir(parents=True, exist_ok=True)
                self.path = db_path
                self._conn = await aiosqlite.connect(str(db_path))
                self._conn.row_factory = aiosqlite.Row
                await self._init_schema()
                return
            except Exception as e:
                last_error = e
                continue
        
        # If all paths fail, raise the last error
        raise last_error if last_error else Exception("Could not connect to any database path")
        self._conn.row_factory = aiosqlite.Row
        await self._init_schema()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    # --- schema -----------------------------------------------------------
    async def _init_schema(self) -> None:
        await self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                language_code TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                first_seen TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS wallets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chain TEXT NOT NULL,
                address TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now')),
                UNIQUE(user_id, chain)
            );
            CREATE TABLE IF NOT EXISTS settings (
                user_id INTEGER PRIMARY KEY,
                slippage REAL NOT NULL DEFAULT 0.05,
                priority_fee REAL NOT NULL DEFAULT 0.000005,
                gas REAL NOT NULL DEFAULT 0.001,
                default_buy_amount REAL NOT NULL DEFAULT 0.1
            );
            CREATE TABLE IF NOT EXISTS copy_targets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chain TEXT NOT NULL,
                address TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                buy_amount REAL,
                slippage REAL,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                role TEXT NOT NULL DEFAULT 'moderator',
                added_by INTEGER,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chain TEXT NOT NULL,
                side TEXT NOT NULL,
                token TEXT,
                amount REAL NOT NULL DEFAULT 0,
                volume REAL NOT NULL DEFAULT 0,
                fee REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'success',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS broadcasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_id INTEGER NOT NULL,
                body TEXT NOT NULL,
                audience TEXT,
                sent INTEGER NOT NULL DEFAULT 0,
                failed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS security_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                user_id INTEGER,
                detail TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS admin_audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                target TEXT,
                detail TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            );
            """
        )
        await self._conn.commit()
        await self._migrate()

    async def _migrate(self) -> None:
        """Add columns/tables missing from older databases (safe to re-run)."""
        cur = await self._conn.execute("PRAGMA table_info(users)")
        cols = [row[1] for row in await cur.fetchall()]
        if "username" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
        if "created_at" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
        if "language_code" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN language_code TEXT")
        if "first_seen" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN first_seen TEXT")
        if "banned" not in cols:
            await self._conn.execute(
                "ALTER TABLE users ADD COLUMN banned INTEGER NOT NULL DEFAULT 0"
            )
        if "banned_at" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN banned_at TEXT")
        if "copy_paused" not in cols:
            await self._conn.execute(
                "ALTER TABLE users ADD COLUMN copy_paused INTEGER NOT NULL DEFAULT 0"
            )
        if "last_seen" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN last_seen TEXT")

        cur = await self._conn.execute("PRAGMA table_info(copy_targets)")
        target_cols = [row[1] for row in await cur.fetchall()]
        if "paused" not in target_cols:
            await self._conn.execute(
                "ALTER TABLE copy_targets ADD COLUMN paused INTEGER NOT NULL DEFAULT 0"
            )
        await self._conn.commit()

    # --- users ------------------------------------------------------------
    async def get_or_create_user(self, user_id: int) -> None:
        await self._conn.execute("INSERT OR IGNORE INTO users(user_id) VALUES (?)", (user_id,))
        await self._conn.commit()

    async def upsert_user(self, user_id: int, username, language_code: str = None) -> None:
        await self._conn.execute(
            "INSERT INTO users(user_id, username, language_code, last_seen, first_seen) VALUES (?,?,?,datetime('now'),datetime('now')) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "username=COALESCE(excluded.username, users.username), "
            "language_code=COALESCE(excluded.language_code, users.language_code), "
            "last_seen=datetime('now')",
            (user_id, username, language_code),
        )
        await self._conn.commit()

    async def list_users(self, limit: int = 100) -> list:
        cur = await self._conn.execute(
            "SELECT * FROM users ORDER BY created_at LIMIT ?", (limit,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_user(self, user_id: int):
        cur = await self._conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def find_users(self, term: str, limit: int = 10) -> list:
        """Lookup by Telegram id, @username (or bare username) or wallet address."""
        term = (term or "").strip()
        if not term:
            return []
        like = f"%{term.lstrip('@')}%"
        cur = await self._conn.execute(
            """
            SELECT DISTINCT u.* FROM users u
            LEFT JOIN wallets w ON w.user_id = u.user_id
            WHERE CAST(u.user_id AS TEXT) = ?
               OR u.username LIKE ?
               OR w.address LIKE ?
            LIMIT ?
            """,
            (term.lstrip("@"), like, like, limit),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def count_users(self) -> int:
        cur = await self._conn.execute("SELECT COUNT(*) FROM users")
        row = await cur.fetchone()
        return int(row[0])

    async def count_active_users(self, hours: int = 24) -> int:
        cur = await self._conn.execute(
            "SELECT COUNT(*) FROM users WHERE last_seen >= datetime('now', ?)",
            (f"-{hours} hours",),
        )
        row = await cur.fetchone()
        return int(row[0])

    async def count_wallets(self) -> int:
        cur = await self._conn.execute("SELECT COUNT(*) FROM wallets")
        row = await cur.fetchone()
        return int(row[0])

    async def count_banned(self) -> int:
        cur = await self._conn.execute("SELECT COUNT(*) FROM users WHERE banned=1")
        row = await cur.fetchone()
        return int(row[0])

    async def list_banned(self, limit: int = 50) -> list:
        cur = await self._conn.execute(
            "SELECT * FROM users WHERE banned=1 ORDER BY banned_at DESC LIMIT ?", (limit,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def is_banned(self, user_id: int) -> bool:
        cur = await self._conn.execute(
            "SELECT banned FROM users WHERE user_id=?", (user_id,)
        )
        row = await cur.fetchone()
        return bool(row and row["banned"])

    async def set_banned(self, user_id: int, banned: bool) -> None:
        await self._conn.execute(
            "INSERT INTO users(user_id, banned, banned_at) VALUES (?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "banned=excluded.banned, "
            "banned_at=CASE WHEN excluded.banned=1 THEN excluded.banned_at ELSE NULL END",
            (user_id, 1 if banned else 0, "datetime('now')" if banned else None),
        )
        await self._conn.commit()

    async def set_copy_paused(self, user_id: int, paused: bool) -> None:
        await self._conn.execute(
            "INSERT INTO users(user_id, copy_paused) VALUES (?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET copy_paused=excluded.copy_paused",
            (user_id, 1 if paused else 0),
        )
        await self._conn.commit()

    async def is_copy_paused(self, user_id: int) -> bool:
        cur = await self._conn.execute(
            "SELECT copy_paused FROM users WHERE user_id=?", (user_id,)
        )
        row = await cur.fetchone()
        return bool(row and row["copy_paused"])

    # --- wallets ----------------------------------------------------------
    async def get_wallet(self, user_id: int, chain: str):
        cur = await self._conn.execute(
            "SELECT * FROM wallets WHERE user_id=? AND chain=?", (user_id, chain)
        )
        row = await cur.fetchone()
        return dict(row) if row else None

    async def set_wallet(self, user_id: int, chain: str, address: str, encrypted_secret: str = None) -> None:
        await self._conn.execute(
            "INSERT INTO wallets(user_id, chain, address, encrypted_secret) VALUES (?,?,?,?) "
            "ON CONFLICT(user_id, chain) DO UPDATE SET address=excluded.address, encrypted_secret=excluded.encrypted_secret",
            (user_id, chain, address, encrypted_secret),
        )
        await self._conn.commit()

    async def remove_wallet(self, user_id: int, chain: str) -> None:
        await self._conn.execute("DELETE FROM wallets WHERE user_id=? AND chain=?", (user_id, chain))
        await self._conn.commit()

    # --- settings ---------------------------------------------------------
    async def get_settings(self, user_id: int) -> dict:
        await self._conn.execute("INSERT OR IGNORE INTO settings(user_id) VALUES (?)", (user_id,))
        await self._conn.commit()
        cur = await self._conn.execute("SELECT * FROM settings WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return dict(row)

    async def update_settings(self, user_id: int, **fields) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        vals = list(fields.values()) + [user_id]
        await self._conn.execute(f"UPDATE settings SET {cols} WHERE user_id=?", vals)
        await self._conn.commit()

    # --- copy targets -----------------------------------------------------
    async def list_copy_targets(self, user_id: int) -> list:
        cur = await self._conn.execute(
            "SELECT * FROM copy_targets WHERE user_id=? ORDER BY id", (user_id,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def add_copy_target(self, user_id: int, chain: str, address: str) -> None:
        await self._conn.execute(
            "INSERT INTO copy_targets(user_id, chain, address) VALUES (?,?,?)",
            (user_id, chain, address),
        )
        await self._conn.commit()

    async def toggle_copy_target(self, target_id: int) -> None:
        await self._conn.execute(
            "UPDATE copy_targets SET active = CASE active WHEN 1 THEN 0 ELSE 1 END WHERE id=?",
            (target_id,),
        )
        await self._conn.commit()

    async def get_copy_target(self, target_id: int):
        cur = await self._conn.execute("SELECT * FROM copy_targets WHERE id=?", (target_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def count_copy_targets(self, user_id: int, active_only: bool = True) -> int:
        sql = "SELECT COUNT(*) FROM copy_targets WHERE user_id=?"
        if active_only:
            sql += " AND active=1"
        cur = await self._conn.execute(sql, (user_id,))
        row = await cur.fetchone()
        return int(row[0])

    # --- admins -----------------------------------------------------------
    async def list_admins(self) -> list:
        cur = await self._conn.execute("SELECT * FROM admins ORDER BY created_at")
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_admin(self, user_id: int):
        cur = await self._conn.execute("SELECT * FROM admins WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def add_admin(self, user_id: int, role: str = "moderator", added_by=None) -> None:
        await self._conn.execute(
            "INSERT INTO admins(user_id, role, added_by) VALUES (?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET role=excluded.role",
            (user_id, role, added_by),
        )
        await self._conn.commit()

    async def remove_admin(self, user_id: int) -> None:
        await self._conn.execute("DELETE FROM admins WHERE user_id=?", (user_id,))
        await self._conn.commit()

    # --- bot settings (runtime config) ------------------------------------
    async def get_all_settings(self) -> dict:
        cur = await self._conn.execute("SELECT key, value FROM bot_settings")
        rows = await cur.fetchall()
        return {r["key"]: r["value"] for r in rows}

    async def get_setting(self, key: str, default=None):
        cur = await self._conn.execute("SELECT value FROM bot_settings WHERE key=?", (key,))
        row = await cur.fetchone()
        return row["value"] if row else default

    async def set_setting(self, key: str, value) -> None:
        await self._conn.execute(
            "INSERT INTO bot_settings(key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, None if value is None else str(value)),
        )
        await self._conn.commit()

    # --- trades -----------------------------------------------------------
    async def record_trade(self, user_id, chain, side, token, amount,
                           volume=0.0, fee=0.0, status="success") -> None:
        await self._conn.execute(
            "INSERT INTO trades(user_id, chain, side, token, amount, volume, fee, status) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (user_id, chain, side, token, amount, volume, fee, status),
        )
        await self._conn.commit()

    async def count_trades(self, user_id: int) -> int:
        cur = await self._conn.execute("SELECT COUNT(*) FROM trades WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return int(row[0])

    async def user_volume(self, user_id: int) -> float:
        cur = await self._conn.execute(
            "SELECT COALESCE(SUM(volume),0) FROM trades WHERE user_id=?", (user_id,)
        )
        row = await cur.fetchone()
        return float(row[0])

    async def user_trade_history(self, user_id: int, limit: int = 10) -> list:
        cur = await self._conn.execute(
            "SELECT * FROM trades WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def trade_stats(self, hours=None) -> dict:
        """Trades / volume / fees, optionally limited to the last `hours`."""
        where, params = "", []
        if hours:
            where = "WHERE created_at >= datetime('now', ?)"
            params = [f"-{hours} hours"]
        cur = await self._conn.execute(
            f"SELECT COUNT(*) AS tx, COALESCE(SUM(volume),0) AS vol, COALESCE(SUM(fee),0) AS fees "
            f"FROM trades {where}",
            params,
        )
        row = await cur.fetchone()
        return {"tx": int(row["tx"]), "vol": float(row["vol"]), "fees": float(row["fees"])}

    async def chain_volume(self, chain: str, hours=None) -> float:
        where, params = "WHERE chain=?", [chain]
        if hours:
            where += " AND created_at >= datetime('now', ?)"
            params.append(f"-{hours} hours")
        cur = await self._conn.execute(
            f"SELECT COALESCE(SUM(volume),0) FROM trades {where}", params
        )
        row = await cur.fetchone()
        return float(row[0])

    async def total_fees(self, chain: str) -> float:
        cur = await self._conn.execute(
            "SELECT COALESCE(SUM(fee),0) FROM trades WHERE chain=?", (chain,)
        )
        row = await cur.fetchone()
        return float(row[0])

    async def top_tokens(self, hours: int = 24, limit: int = 3) -> list:
        cur = await self._conn.execute(
            """
            SELECT token, COALESCE(SUM(volume),0) AS vol, COUNT(*) AS tx
            FROM trades
            WHERE token IS NOT NULL AND token != ''
              AND created_at >= datetime('now', ?)
            GROUP BY token
            ORDER BY vol DESC
            LIMIT ?
            """,
            (f"-{hours} hours", limit),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def count_failed_tx(self, hours: int = 24) -> int:
        cur = await self._conn.execute(
            "SELECT COUNT(*) FROM trades WHERE status!='success' AND created_at >= datetime('now', ?)",
            (f"-{hours} hours",),
        )
        row = await cur.fetchone()
        return int(row[0])

    # --- broadcasts -------------------------------------------------------
    async def record_broadcast(self, admin_id, body, audience, sent, failed) -> int:
        cur = await self._conn.execute(
            "INSERT INTO broadcasts(admin_id, body, audience, sent, failed) VALUES (?,?,?,?,?)",
            (admin_id, body, audience, sent, failed),
        )
        await self._conn.commit()
        return int(cur.lastrowid)

    async def list_broadcasts(self, limit: int = 10) -> list:
        cur = await self._conn.execute(
            "SELECT * FROM broadcasts ORDER BY id DESC LIMIT ?", (limit,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # --- security / audit -------------------------------------------------
    async def log_security_event(self, kind: str, user_id=None, detail=None) -> None:
        await self._conn.execute(
            "INSERT INTO security_events(kind, user_id, detail) VALUES (?,?,?)",
            (kind, user_id, detail),
        )
        await self._conn.commit()

    async def count_security_events(self, kind: str, hours: int = 24) -> int:
        cur = await self._conn.execute(
            "SELECT COUNT(*) FROM security_events WHERE kind=? AND created_at >= datetime('now', ?)",
            (kind, f"-{hours} hours"),
        )
        row = await cur.fetchone()
        return int(row[0])

    async def list_security_events(self, limit: int = 20) -> list:
        cur = await self._conn.execute(
            "SELECT * FROM security_events ORDER BY id DESC LIMIT ?", (limit,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def log_admin_action(self, admin_id, action, target=None, detail=None) -> None:
        await self._conn.execute(
            "INSERT INTO admin_audit_logs(admin_id, action, target, detail) VALUES (?,?,?,?)",
            (admin_id, action, target, detail),
        )
        await self._conn.commit()

    async def list_audit_logs(self, limit: int = 20) -> list:
        cur = await self._conn.execute(
            "SELECT * FROM admin_audit_logs ORDER BY id DESC LIMIT ?", (limit,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


db = Database()
