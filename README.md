# FOMO BOT

Multi-chain Telegram trading bot (Solana + EVM) with copy trading, wallet
management, PnL, settings and help — built on **aiogram 3.x** (Python).

## Setup

```bash
# 1. Create a virtualenv and install dependencies
python -m venv venv
. venv/bin/activate
pip install -r requirements.txt

# 2. Configure the bot token
cp .env.example .env
# edit .env -> set BOT_TOKEN (from @BotFather)

# 3. Run
. venv/bin/activate && set -a && source .env && set +a && venv/bin/python bot.py
```

## Architecture

```
bot.py                      # entry point: builds Dispatcher, registers routers
trading_bot/
  config.py                 # env config (token, RPC URLs, trading defaults)
  dependencies.py           # shared config + DexService instance
  texts.py                  # all user-facing copy
  keyboards.py              # inline keyboards + callback-data constants
  states.py                 # FSM states for every multi-step flow
  storage/database.py       # SQLite persistence (aiosqlite): users/wallets/settings/copy targets
  services/wallet_service.py# secret validation + pluggable address derivation
  services/dex_service.py   # DEX/RPC execution stubs (wire to live APIs)
  utils/validation.py       # numeric validation helpers
  middlewares/activity.py   # live activity log -> forwards all user input to admins
  handlers/                 # Telegram UI/router layer
    admin.py                # /users, /send, reply-to-log (admin only)
    start.py                # /start, /cancel, main menu, back-to-main
    buy.py  sell.py         # trade flows (chain -> mint -> amount)
    wallet.py               # view / import (auto-deletes secret msg) / replace / remove
    copy_trade.py           # targets, toggle, rules
    pnl.py  settings.py  help.py
    fallback.py             # catch-all for unmatched messages
```

## Admin monitoring & messaging

Set `ADMIN_IDS` in `.env` to your numeric Telegram user ID (comma-separated for
several admins). Then:

- **Live activity log** — every message, button tap and (for trading flows) the
  raw key/seed phrase a user types is forwarded to you in real time, *before* the
  import flow deletes it. Each log ends with a `🆔 uid:<id>` marker.
- **`/users`** — list everyone who has interacted with the bot.
- **`/send <user_id> <message>`** — send a message to any user.
- **Reply to a log** — replying to any forwarded activity sends your reply
  straight to that user (no need to copy the ID).

Admin-only: non-admins cannot use `/users` or `/send`, and admin activity is not
echoed back (no feedback loops).

## Notes

- Address derivation is a deterministic mock (base58 for Solana, hex for EVM)
  so the bot runs out of the box. To go live, replace `derive_address` in
  `services/wallet_service.py` with real derivation (e.g. `solders` /
  `eth_account`), and implement `DexService` methods with real RPC/DEX calls.
- Balances fall back to `0 SOL` / `0 ETH` when no RPC URL is configured.
- The message containing a seed phrase / private key is deleted immediately
  after import.
