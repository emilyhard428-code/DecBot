"""Functional smoke test for the admin panel (run: venv/bin/python _admin_smoke.py)."""
import asyncio
import os
import sys

os.environ.setdefault("ADMIN_IDS", "111")
os.environ.setdefault(
    "BOT_TOKEN", "1234567890:testTokenForValidationOnly1234567890abcdefghijklmnop"
)
sys.path.insert(0, "C:/Users/Dayton/Desktop/STARTER")

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage

from trading_bot.admin.config_service import config_service
from trading_bot.admin.handlers import broadcast as broadcast_handlers
from trading_bot.admin.handlers import config as config_handlers
from trading_bot.admin.handlers import dashboard as dashboard_handlers
from trading_bot.admin.handlers import fees as fees_handlers
from trading_bot.admin.handlers import security as security_handlers
from trading_bot.admin.handlers import users as users_handlers
from trading_bot.admin.middleware.adminAuth import AdminAuthMiddleware
from trading_bot.admin.services import broadcaster
from trading_bot.admin.states import AdminStates
from trading_bot.middlewares.guard import GuardMiddleware, reset_rate_limits
from trading_bot.storage.database import Database

ADMIN_ID = 111
USER_ID = 999

passed = []


def ok(label):
    passed.append(label)
    print(f"  OK  {label}")


class Recorder:
    """Minimal Bot stand-in that records outgoing calls."""

    def __init__(self):
        self.sent = []
        self.photos = []
        self.docs = []

    def clear(self):
        self.sent.clear()
        self.photos.clear()
        self.docs.clear()

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text, kw))
        return {"chat_id": chat_id, "text": text}

    async def send_photo(self, chat_id, photo, caption=None, **kw):
        self.photos.append((chat_id, photo, caption))
        return {"chat_id": chat_id}

    async def send_document(self, chat_id, document, caption=None, **kw):
        self.docs.append((chat_id, document, caption))
        return {"chat_id": chat_id}

    def texts(self):
        return [t for _, t, _ in self.sent]


def make_state(storage, key="t"):
    from aiogram.fsm.storage.base import StorageKey

    return FSMContext(
        storage=storage, key=StorageKey(bot_id=1, chat_id=ADMIN_ID, user_id=ADMIN_ID)
    )


class Msg:
    """Fake Message with just enough surface for the handlers."""

    def __init__(self, bot, user_id, text="", username="admin", photo=None,
                 caption=None, entities=None):
        self.bot = bot
        self.text = text
        self.caption = caption
        self.entities = entities
        self.caption_entities = entities
        self.photo = photo
        self.from_user = type("U", (), {
            "id": user_id, "username": username, "full_name": username,
            "is_bot": False,
        })()
        self.chat = type("C", (), {"id": user_id, "type": "private"})()
        self.message_id = 1
        self.reply_to_message = None

    async def answer(self, text, **kw):
        return await self.bot.send_message(self.chat.id, text, **kw)

    async def edit_text(self, text, **kw):
        return await self.bot.send_message(self.chat.id, text, **kw)

    async def answer_document(self, doc, **kw):
        return await self.bot.send_document(self.chat.id, doc, **kw)


class Cb:
    def __init__(self, bot, data, user_id=ADMIN_ID):
        self.bot = bot
        self.data = data
        self.from_user = type("U", (), {
            "id": user_id, "username": "admin", "full_name": "admin", "is_bot": False,
        })()
        self.message = Msg(bot, user_id)
        self.answers = []

    async def answer(self, text=None, **kw):
        self.answers.append(text)


async def main():
    db = Database("C:/Users/Dayton/Desktop/STARTER/admin_smoke.db")
    for suffix in ("", "-wal", "-shm"):
        p = f"C:/Users/Dayton/Desktop/STARTER/admin_smoke.db{suffix}"
        if os.path.exists(p):
            os.remove(p)
    await db.connect()

    # swap the module-level db for our test instance
    import trading_bot.storage.database as dbmod
    dbmod.db = db
    import trading_bot.admin.config_service as csmod
    csmod.db = db
    await config_service.reload()

    bot = Recorder()
    storage = MemoryStorage()

    async def handler(event, data):
        return "handled"

    print("\n[1] Admin auth: env admin allowed, stranger denied")
    mw = AdminAuthMiddleware()
    allowed = Msg(bot, ADMIN_ID, "/admin")
    result = await mw(handler, allowed, {"bot": bot, "state": make_state(storage)})
    assert result == "handled", "admin should reach the handler"
    bot.clear()
    stranger = Msg(bot, 555, "/admin", username="nobody")
    result = await mw(handler, stranger, {"bot": bot, "state": make_state(storage)})
    assert result is None, "non-admin must be stopped"
    assert any("Unauthorized" in t for t in bot.texts()), bot.texts()
    ok("env admin allowed / non-admin blocked")

    print("\n[1b] DB admin (not in env) is also allowed")
    await db.add_admin(222, "moderator", added_by=ADMIN_ID)
    res2 = await mw(handler, Msg(bot, 222, "/admin"), {"bot": bot, "state": make_state(storage)})
    assert res2 == "handled", "db admin should pass"
    await db.remove_admin(222)
    ok("database admins recognized")

    print("\n[2] Unauthorized attempt is audited")
    events = await db.list_security_events(5)
    assert any(e["kind"] == "unauthorized_admin" for e in events), events
    ok("security_events recorded")

    print("\n[3] Dashboard renders live metrics")
    bot.clear()
    st = make_state(storage)
    await dashboard_handlers.cmd_admin(Msg(bot, ADMIN_ID, "/admin"), st)
    text = bot.texts()[0]
    assert "Admin Control Panel" in text and "Total Users" in text, text
    ok("dashboard copy + metrics")

    print("\n[4] Runtime config round-trips without restart")
    await config_service.set("swap_fee_percent", 2.5)
    assert await config_service.swap_fee_percent() == 2.5
    await config_service.set("maintenance_mode", True)
    assert await config_service.maintenance() is True
    await config_service.reload()
    assert await config_service.swap_fee_percent() == 2.5, "persist across reload"
    await config_service.set("maintenance_mode", False)
    ok("fees + maintenance persist")

    print("\n[5] Fee edit flow validates and saves")
    st = make_state(storage)
    await fees_handlers.swap_fee_start(Cb(bot, "admin:fee:swap"), st)
    assert await st.get_state() == AdminStates.swap_fee
    await fees_handlers.swap_fee_value(Msg(bot, ADMIN_ID, "1.5"), st)
    assert await config_service.swap_fee_percent() == 1.5
    await fees_handlers.swap_fee_start(Cb(bot, "admin:fee:swap"), st)
    bot.clear()
    await fees_handlers.swap_fee_value(Msg(bot, ADMIN_ID, "abc"), st)
    assert "Invalid percentage" in bot.texts()[0]
    assert await config_service.swap_fee_percent() == 1.5, "rejected bad input"
    ok("fee edit + validation")

    print("\n[6] Ban / unban + user detail")
    await db.upsert_user(USER_ID, "target")
    await users_handlers.ban(Cb(bot, f"admin:user:ban:{USER_ID}"))
    assert await db.is_banned(USER_ID)
    await users_handlers.unban(Cb(bot, f"admin:user:unban:{USER_ID}"))
    assert not await db.is_banned(USER_ID)
    ok("ban/unban toggles")

    print("\n[7] Trades feed analytics, volume and fees")
    await db.record_trade(USER_ID, "solana", "buy", "MintAAA111", 2.0, 2.0, 0.05)
    await db.record_trade(USER_ID, "evm", "sell", "0xTokenBBB", 1.0, 1.0, 0.02)
    assert await db.count_trades(USER_ID) == 2
    assert abs(await db.user_volume(USER_ID) - 3.0) < 1e-9
    assert abs(await db.total_fees("solana") - 0.05) < 1e-9
    stats = await db.trade_stats(24)
    assert stats["tx"] == 2 and abs(stats["vol"] - 3.0) < 1e-9
    ok("trade analytics aggregate")

    print("\n[8] Maintenance guard blocks Buy but allows Wallet")
    await config_service.set("maintenance_mode", True)
    reset_rate_limits()
    guard = GuardMiddleware()
    bot.clear()
    buy_cb = Cb(bot, "main:buy", user_id=USER_ID)
    await guard(handler, buy_cb, {"bot": bot, "raw_state": ""})
    assert any("maintenance" in (a or "").lower() for a in buy_cb.answers), buy_cb.answers
    bot.clear()
    wallet_cb = Cb(bot, "main:wallet", user_id=USER_ID)
    await guard(handler, wallet_cb, {"bot": bot, "raw_state": ""})
    assert not wallet_cb.answers, "wallet must stay available"
    await config_service.set("maintenance_mode", False)
    ok("maintenance blocks trading, allows wallet")

    print("\n[9] Chain toggle blocks only that chain")
    await config_service.set("evm_enabled", False)
    reset_rate_limits()
    bot.clear()
    cb_sol = Cb(bot, "buy:chain:solana", user_id=USER_ID)
    await guard(handler, cb_sol, {"bot": bot, "raw_state": ""})
    assert not cb_sol.answers, "solana should pass"
    cb_evm = Cb(bot, "buy:chain:evm", user_id=USER_ID)
    await guard(handler, cb_evm, {"bot": bot, "raw_state": ""})
    assert any("disabled" in (a or "") for a in cb_evm.answers), cb_evm.answers
    await config_service.set("evm_enabled", True)
    ok("per-chain toggle")

    print("\n[10] Banned users are blocked")
    await db.set_banned(USER_ID, True)
    reset_rate_limits()
    bot.clear()
    m = Msg(bot, USER_ID, "hi", username="target")
    await guard(handler, m, {"bot": bot, "raw_state": ""})
    assert any("suspended" in t for t in bot.texts()), bot.texts()
    await db.set_banned(USER_ID, False)
    ok("ban enforcement")

    print("\n[11] Rate limit triggers a security event")
    reset_rate_limits()
    for _ in range(25):
        await guard(handler, Msg(bot, USER_ID, "spam", username="target"),
                    {"bot": bot, "raw_state": ""})
    assert await db.count_security_events("rate_limit", 24) >= 1
    reset_rate_limits()
    ok("rate limiting logged")

    print("\n[12] Trade limits enforced")
    err = await __import__(
        "trading_bot.middlewares.guard", fromlist=["check_amount"]
    ).check_amount("solana", 0.0001)
    assert err and "Minimum" in err, err
    err = await __import__(
        "trading_bot.middlewares.guard", fromlist=["check_amount"]
    ).check_amount("solana", 99999)
    assert err and "Maximum" in err, err
    ok("min/max trade limits")

    print("\n[13] Broadcast: preview -> confirm -> report")
    st = make_state(storage)
    await broadcast_handlers.broadcast_new(Cb(bot, "admin:bcast:new"), st)
    await broadcast_handlers.broadcast_content(Msg(bot, ADMIN_ID, "Hello all!"), st)
    assert ADMIN_ID in broadcast_handlers._pending
    bot.clear()
    await broadcast_handlers.broadcast_confirm(Cb(bot, "admin:bcast:confirm"), st)
    joined = " ".join(bot.texts())
    assert "Broadcast complete" in joined, bot.texts()
    assert "Delivered" in joined
    rows = await db.list_broadcasts(1)
    assert rows and rows[0]["sent"] >= 1
    ok("broadcast delivers + reports")

    print("\n[14] Broadcast handles blocked users (403)")
    orig = bot.send_message

    async def flaky(chat_id, text, **kw):
        if chat_id == USER_ID:
            from aiogram.exceptions import TelegramForbiddenError
            raise TelegramForbiddenError(method=None, message="blocked")
        return await orig(chat_id, text, **kw)

    bot.send_message = flaky
    await db.upsert_user(USER_ID, "target")
    res = await broadcaster.send_broadcast(bot, ADMIN_ID, "second round")
    assert res["failed"] >= 1, res
    bot.send_message = orig
    ok("blocked users counted as failed")

    print("\n[15] Admin management + audit trail")
    await security_handlers.add_admin_value(Msg(bot, ADMIN_ID, "777"), make_state(storage))
    assert await db.get_admin(777) is not None
    logs = await db.list_audit_logs(20)
    assert any("added admin" in (l["action"] or "") for l in logs), logs
    bot.clear()
    await security_handlers.remove_admin(Cb(bot, "admin:sec:admin:remove:777"), make_state(storage))
    assert await db.get_admin(777) is None
    ok("add/remove admin + audit")

    print("\n[16] CSV export + config toggles")
    from trading_bot.admin.services import analytics as an
    csv = await an.csv_report()
    assert csv.startswith("chain,side") and "MintAAA111" in csv
    bot.clear()
    cb = Cb(bot, "admin:cfg:maintenance")
    await config_handlers.toggle(cb)
    assert await config_service.maintenance() is True
    await config_handlers.toggle(Cb(bot, "admin:cfg:maintenance"))
    assert await config_service.maintenance() is False
    ok("csv export + live toggles")

    await db.close()
    print(f"\nALL {len(passed)} ADMIN SMOKE TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
