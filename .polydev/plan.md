## Admin Panel & Management Module

I'll add a self-contained `trading_bot/admin/` package (handlers / menus / services / middleware) and extend the DB + user bot so the admin panel has real data to show and real control over runtime behaviour.

### Stage 1 — Data layer (`storage/database.py`)
New tables, created idempotently with migrations for existing DBs:
- `admins(user_id, role, added_by, created_at)` — roles `super_admin` / `moderator`.
- `bot_settings(key, value)` — cached runtime config (maintenance, chain toggles, fees, treasury wallets, min/max limits, RPC URLs).
- `trades(id, user_id, chain, side, token, amount, price_usd, fee, status, created_at)` — every buy/sell writes a row so analytics/volume/fees are real.
- `broadcasts(id, admin_id, body, audience, sent, failed, created_at)`.
- `security_events(id, kind, user_id, detail, created_at)` — unauthorized attempts, failed tx, rate limits.
- `admin_audit_logs(id, admin_id, action, target, detail, created_at)`.
- `users` gains `banned`, `banned_at`, `copy_paused`, `last_seen`.
- `copy_targets` gains `paused` (per-user copy pause).
- New CRUD: user lookup (by id / @username / wallet address), ban/unban, counts, admin add/remove/list, audit insert/list, settings get/set, trade insert + analytics aggregates, broadcast insert/list.

### Stage 2 — Admin core
- `admin/config_service.py` — `bot_settings` read/write with an in-memory cache, typed getters (`maintenance_mode`, `solana_enabled`, `evm_enabled`, `copy_enabled`, `swap_fee_percent`, `copy_fee_percent`, `solana_fee_wallet`, `evm_fee_wallet`, `min/max trade`, RPC URLs) and `reload()`. Changes apply instantly, no restart.
- `admin/middleware/adminAuth.py` — `isAdmin` guard: allows `ADMIN_IDS` env ∪ `admins` table; blocks non-admins on `/admin`, `admin:*` callbacks and admin FSM states with `⛔ Unauthorized access.` + a `security_events` row. Also exposes `is_admin()` / `admin_role()` helpers used by the `🛡️ Admin` button.
- `admin/menus.py` — every inline keyboard from the spec (dashboard, users, user detail, fees, broadcast, config, analytics, security, manage admins) + `admin:*` callback constants.
- `admin/texts.py` — exact copy for all 7 screens, prompts, validation errors, maintenance notice, unauthorized notice.

### Stage 3 — Admin services
- `admin/services/analytics.py` — 24h / 7d / all-time trades, volume (SOL + ETH), fees, top tokens, active-24h users, failed tx, rate-limit triggers.
- `admin/services/broadcaster.py` — queued broadcast with ~25 msg/s rate limiting, `TelegramRetryAfter` handling, 403/blocked counting, final `Delivered: X | Failed/Blocked: Y` report, stored in `broadcasts`.

### Stage 4 — Admin handlers
- `dashboard.py` — `/admin` dashboard (Screen 1), `🔄 Refresh`, `❌ Close`.
- `users.py` — Screen 2 list, lookup by id/@username/address, user detail (Screen 2b), ban/unban, trade history, pause copy-trades, banned list, recent users.
- `fees.py` — Screen 3 + stateful validated edits for swap fee %, copy fee %, SOL/EVM treasury wallets.
- `broadcast.py` — Screen 4 + new broadcast (text/photo/Markdown), preview with recipient count, confirm/cancel, test-to-me, past broadcasts.
- `config.py` — Screen 5 toggles (maintenance, copy trade, Solana, EVM), trade limits, RPC endpoints (masked display).
- `analytics.py` — Screen 6 + CSV export.
- `security.py` — Screen 7, full audit log, error logs, manage admins (add/remove by ID, role assign — super_admin only).

### Stage 5 — User-bot integration
- `start.py` — show `🛡️ Admin` button on `/start` only for authorized admins.
- `middlewares/guard.py` — maintenance interceptor: blocks Buy/Sell/Copy-Trade with `🛠️ The bot is currently undergoing scheduled maintenance. Trading will resume shortly.` while Wallet/PnL keep working; also blocks banned users and enforces min/max trade limits.
- `buy.py` / `sell.py` / `copy_trade.py` — record trades into `trades`, apply fee from runtime config, respect chain toggles.
- `bot.py` — register admin routers first, admin middleware, guard middleware.

### Stage 6 — Verification
- Compile check, import check, and a functional smoke test of: admin auth (allowed/denied), audit logging, settings round-trip, ban/unban, analytics aggregates, maintenance interception, and broadcaster rate-limit/blocked handling.
- Update `README.md` + `AGENTS.md`.