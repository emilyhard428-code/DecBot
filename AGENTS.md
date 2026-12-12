# Project Notes

## Running the bot
- Activate venv: `. venv/bin/activate` (deps already installed: aiogram 3.x, aiosqlite, python-dotenv).
- Token lives in `.env` (`BOT_TOKEN`). Copy `.env.example` -> `.env`.
- Start: `. venv/bin/activate && set -a && source .env && set +a && venv/bin/python bot.py`

## Architecture / gotchas
- Telegram UI/router in `trading_bot/handlers/`; FSM states in `states.py`; copy in `texts.py` (HTML parse mode); keyboards in `keyboards.py`.
- Wallet address derivation in `services/wallet_service.py` is a deterministic MOCK (base58/hex from hash). Wire real derivation (solders/eth_account) and implement `DexService` methods for live trading.
- SQLite DB `fomo_bot.db` auto-created at project root on startup; opened on bot startup, closed on shutdown.
- Import flow deletes the user's message containing the key/seed immediately.
- `fallback.py` router must be included LAST so state handlers win.
- `admin.py` router must be included FIRST (before state routers) so admin commands win.
- Admin features need `ADMIN_IDS` in `.env` (comma-separated numeric Telegram IDs); empty = no logging, no admin commands.
- `middlewares/activity.py` is registered as an OUTER middleware on `dp.message` + `dp.callback_query`, so it sees input before handlers delete it. It must never raise (wrapped in try/except) or user flows break.
- Activity logs end with `🆔 uid:<id>`; `admin.reply_to_activity` parses that marker to route replies. Don't change the marker format without updating both files.
- aiogram 3.33: `Message.answer()` returns an awaitable `SendMessage` method (auto-generated shortcut), NOT a `bot.send_message` call — mock the session (`BaseSession.make_request`) when testing handlers.
- aiogram `Message` objects are frozen pydantic models: set `reply_to_message` via the constructor, not attribute assignment.
