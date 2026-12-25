"""Admin-facing copy (HTML parse mode)."""
from trading_bot.admin.config_service import mask_url

UNAUTHORIZED = "⛔ Unauthorized access."

MAINTENANCE_NOTICE = (
    "🛠️ The bot is currently undergoing scheduled maintenance. Trading will resume shortly."
)
BANNED_NOTICE = "🚫 Your access to this bot has been suspended."
CHAIN_DISABLED = "⛔ Trading on {chain} is currently disabled."
COPY_DISABLED = "⛔ Copy trading is currently disabled."

INVALID_NUMBER = "❌ Invalid number. Send a numeric value (e.g. `1.0`)."
INVALID_PERCENT = "❌ Invalid percentage. Send a number between `0` and `100`."
INVALID_ADDRESS = "❌ That doesn't look like a valid address. Try again."
INVALID_USER_ID = "❌ Invalid Telegram user ID. Send the numeric ID."
CANCELLED = "✖️ Cancelled."

BROADCAST_PROMPT = (
    "Send the message (text, photo, or formatted Markdown) you want to broadcast. "
    "Send /cancel to abort."
)
BROADCAST_PREVIEW = (
    "📢 **Broadcast Preview**\n\n"
    "👥 Recipients: **{count}**\n\n"
    "Confirm to send, or cancel."
)
BROADCAST_SENDING = "📤 Sending broadcast… this may take a moment."
BROADCAST_REPORT = (
    "✅ **Broadcast complete**\n\n"
    "📬 Delivered: **{sent}**\n"
    "🚫 Failed/Blocked: **{failed}**"
)
BROADCAST_TEST_SENT = "🧪 Test broadcast sent to you."
BROADCAST_EMPTY = "📭 No broadcasts yet."

ADMIN_ADDED = "✅ Admin <code>{user_id}</code> added as <code>{role}</code>."
ADMIN_REMOVED = "✅ Admin <code>{user_id}</code> removed."
ADMIN_ADD_PROMPT = (
    "➕ **Add Admin**\n\nSend the Telegram user ID to grant admin access "
    "(role: `moderator`). Send /cancel to abort."
)
ADMIN_REMOVE_PROMPT = "➖ **Remove Admin**\n\nChoose an admin to remove:"
ADMIN_LIST_EMPTY = "📭 No database admins. Env `ADMIN_IDS` are super admins."
SUPER_ONLY = "⛔ Only super admins can manage admins."

FEE_SWAP_PROMPT = "✏️ Send the new **swap fee %** (e.g. `1.0`). Send /cancel to abort."
FEE_COPY_PROMPT = "✏️ Send the new **copy-trade fee %** (e.g. `0.5`). Send /cancel to abort."
FEE_WALLET_SOL_PROMPT = (
    "🔑 Send the **Solana** treasury (fee) wallet address. Send /cancel to abort."
)
FEE_WALLET_EVM_PROMPT = "🔑 Send the **EVM** treasury (fee) wallet address. Send /cancel to abort."

LIMITS_PROMPT = (
    "📏 **Set Trade Limits**\n\n"
    "Send four numbers separated by spaces:\n"
    "`<min_sol> <max_sol> <min_eth> <max_eth>`\n\n"
    "Example: `0.01 100 0.005 10`"
)
RPC_SOL_PROMPT = "🌐 Send the new **Solana RPC URL**. Send /cancel to abort."
RPC_EVM_PROMPT = "🌐 Send the new **EVM RPC URL**. Send /cancel to abort."

CLOSED = "✅ Admin panel closed."


# --- Screens ---------------------------------------------------------------
def dashboard(cfg: dict, stats: dict) -> str:
    status = "🔴 Maintenance" if cfg["maintenance"] else "🟢 Online (Solana & EVM)"
    return (
        "🛡️ **Admin Control Panel**\n\n"
        f"**System Status:** {status}\n"
        f"**Total Users:** `{stats['total_users']}` (`{stats['active_24h']}` active 24h)\n"
        f"**24h Volume:** `{stats['vol_sol']:.4f} SOL` | `{stats['vol_eth']:.4f} ETH`\n"
        f"**Fees Collected (24h):** `{stats['fees_24h']:.6f}`\n\n"
        "Select an administrative module below:"
    )


def users(cfg: dict, stats: dict) -> str:
    return (
        "👥 **User Management**\n\n"
        f"Total Registered: `{stats['total_users']}`\n"
        f"Imported Wallets: `{stats['wallets']}`\n"
        f"Banned Users: `{stats['banned']}`\n\n"
        "Search by Telegram User ID, `@username`, or public wallet address, "
        "or choose an action:"
    )


def user_detail(user: dict, info: dict) -> str:
    uname = f"@{user['username']}" if user.get("username") else "—"
    status = "🔴 Banned" if user.get("banned") else "🟢 Active"
    joined = (user.get("created_at") or "—")[:10]
    language = user.get("language_code") or "—"
    first_seen = (user.get("first_seen") or "—")[:10]

    sol = info.get("solana")
    evm = info.get("evm")
    sol_line = f"{sol['address']} ({sol['balance']})" if sol else "None"
    evm_line = f"{evm['address']} ({evm['balance']})" if evm else "None"

    return (
        "👤 **User Profile**\n\n"
        f"**ID:** <code>{user['user_id']}</code> ({uname})\n"
        f"**Joined:** {joined}\n"
        f"**Location:** {language}\n"
        f"**Account Since:** {first_seen}\n"
        f"**Status:** {status}\n"
        f"**Solana Wallet:** {sol_line}\n"
        f"**EVM Wallet:** {evm_line}\n"
        f"**Total Trades:** {info['trades']} | **Volume:** {info['volume']:.4f}\n"
        f"**Active Copy-Trades:** {info['copy_targets']}"
    )


def user_history(user_id: int, trades: list) -> str:
    if not trades:
        return f"📜 **Trade History** — user <code>{user_id}</code>\n\nNo trades recorded."
    lines = [f"📜 **Trade History** — user <code>{user_id}</code>\n"]
    for t in trades:
        token = (t.get("token") or "—")
        if len(token) > 12:
            token = token[:6] + "…" + token[-4:]
        lines.append(
            f"• `{t['created_at']}` {t['side'].upper()} {token} "
            f"`{t['amount']:.4f}` ({t['status']})"
        )
    return "\n".join(lines)


def fees(cfg: dict, totals: dict) -> str:
    return (
        "💰 **Fee & Treasury Settings**\n\n"
        f"**Swap Fee:** `{cfg['swap_fee']:.1f}%`\n"
        f"**Copy-Trade Fee:** `{cfg['copy_fee']:.1f}%`\n"
        f"**Solana Fee Wallet:** `{cfg['sol_wallet'] or 'not set'}`\n"
        f"**EVM Fee Wallet:** `{cfg['evm_wallet'] or 'not set'}`\n"
        f"**Total Fees Earned:** `{totals['sol']:.6f} SOL` | `{totals['eth']:.6f} ETH`"
    )


def broadcast_center(active_count: int) -> str:
    return (
        "📢 **Broadcast Center**\n\n"
        f"Target Audience: **All Active Users (`{active_count}`)**\n\n"
        "Choose an option:"
    )


def broadcast_history(broadcasts: list) -> str:
    if not broadcasts:
        return BROADCAST_EMPTY
    lines = ["📜 **Past Broadcasts**\n"]
    for b in broadcasts:
        body = (b.get("body") or "").replace("\n", " ")[:40]
        lines.append(
            f"• `{b['created_at']}` — {body}…\n"
            f"  📬 `{b['sent']}` | 🚫 `{b['failed']}`"
        )
    return "\n".join(lines)


def bot_config(cfg: dict) -> str:
    def flag(on: bool) -> str:
        return "🟢 Active" if on else "🔴 Disabled"

    trading = "🔴 Maintenance" if cfg["maintenance"] else "🟢 Enabled"
    return (
        "⚙️ **Bot Configuration & Controls**\n\n"
        f"**Trading Status:** `{trading}`\n"
        f"**Solana Chain:** {flag(cfg['solana'])} | **EVM Chain:** {flag(cfg['evm'])}\n"
        f"**Copy Trading:** {flag(cfg['copy'])}\n"
        f"**Min Trade:** `{cfg['min_sol']:g} SOL` / `{cfg['min_eth']:g} ETH`\n"
        f"**Max Trade:** `{cfg['max_sol']:g} SOL` / `{cfg['max_eth']:g} ETH`\n"
        f"**Solana RPC:** `{mask_url(cfg['sol_rpc'])}` (🟢 Healthy)\n"
        f"**EVM RPC:** `{mask_url(cfg['evm_rpc'])}` (🟢 Healthy)"
    )


def analytics(stats: dict, top: list) -> str:
    def row(label: str, s: dict) -> str:
        return f"**{label}:** `{s['tx']}` trades | `{s['vol']:.4f}` volume | `{s['fees']:.6f}` fees"

    lines = [
        "📊 **Platform Analytics**\n",
        row("24h", stats["d1"]),
        row("7d", stats["d7"]),
        row("All-Time", stats["all"]),
        "",
        "**Top Traded Tokens (24h):**",
    ]
    if not top:
        lines.append("1. —")
    else:
        for i, t in enumerate(top, 1):
            token = t["token"]
            short = token if len(token) <= 12 else token[:6] + "…" + token[-4:]
            lines.append(f"{i}. `{short}` — `{t['vol']:.4f}`")
    return "\n".join(lines)


def security(failed: int, rate_limits: int, audit: list) -> str:
    lines = [
        "🚨 **Security & Audit Logs**\n",
        f"**Failed Tx (24h):** `{failed}`",
        f"**Rate-Limit Triggers (24h):** `{rate_limits}`\n",
        "**Recent Admin Actions:**",
    ]
    if not audit:
        lines.append("• —")
    else:
        for a in audit[:5]:
            detail = a.get("detail") or ""
            lines.append(f"• <code>{a['admin_id']}</code> {a['action']} {detail} (`{a['created_at']}`)")
    return "\n".join(lines)


def audit_log(logs: list) -> str:
    if not logs:
        return "📋 **Full Audit Log**\n\nNo admin actions recorded."
    lines = ["📋 **Full Audit Log**\n"]
    for a in logs:
        target = f" → {a['target']}" if a.get("target") else ""
        lines.append(
            f"• <code>{a['created_at']}</code> <code>{a['admin_id']}</code> {a['action']}{target}"
            + (f" — {a['detail']}" if a.get("detail") else "")
        )
    return "\n".join(lines)


def error_logs(events: list) -> str:
    if not events:
        return "⚠️ **Error Logs**\n\nNo security events recorded."
    lines = ["⚠️ **Error Logs**\n"]
    for e in events:
        uid = f" <code>{e['user_id']}</code>" if e.get("user_id") else ""
        lines.append(f"• `{e['created_at']}` {e['kind']}{uid} — {e.get('detail') or ''}")
    return "\n".join(lines)


def manage_admins(admins: list, env_ids) -> str:
    lines = ["🛡️ **Manage Admins**\n"]
    if env_ids:
        lines.append("**Env super admins:** " + ", ".join(f"<code>{i}</code>" for i in sorted(env_ids)))
    if not admins:
        lines.append("**Database admins:** —")
    else:
        lines.append("**Database admins:**")
        for a in admins:
            lines.append(f"• <code>{a['user_id']}</code> — {a['role']}")
    return "\n".join(lines)


def lookup_prompt() -> str:
    return (
        "🔍 **Lookup User**\n\n"
        "Send a Telegram user ID, `@username`, or public wallet address."
    )


def lookup_not_found(term: str) -> str:
    return f"🔍 No user found for <code>{term}</code>."


def lookup_found(matches: list) -> str:
    lines = [f"🔍 **{len(matches)} user(s) found**\n"]
    for u in matches:
        uname = f" (@{u['username']})" if u.get("username") else ""
        lines.append(f"• <code>{u['user_id']}</code>{uname}")
    lines.append("\nTap a user below to view details.")
    return "\n".join(lines)


def recent_users(users: list) -> str:
    if not users:
        return "📋 No users yet."
    lines = ["📋 **Recent Users**\n"]
    for u in users:
        uname = f" (@{u['username']})" if u.get("username") else ""
        lines.append(f"• <code>{u['user_id']}</code>{uname} — `{u.get('created_at', '—')}`")
    return "\n".join(lines)


def banned_list(users: list) -> str:
    if not users:
        return "🚫 **Banned List**\n\nNo banned users."
    lines = ["🚫 **Banned List**\n"]
    for u in users:
        uname = f" (@{u['username']})" if u.get("username") else ""
        lines.append(f"• <code>{u['user_id']}</code>{uname}")
    return "\n".join(lines)


def lookup_results_kb(matches: list):
    from trading_bot.admin.menus import CB_ADMIN_USER_DETAIL, _btn
    from aiogram.types import InlineKeyboardMarkup

    rows = [[_btn(f"👤 {u['user_id']}", f"{CB_ADMIN_USER_DETAIL}{u['user_id']}")] for u in matches]
    rows.append([_btn("⬅️ Back", "admin:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)