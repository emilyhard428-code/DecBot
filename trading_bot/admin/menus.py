"""Admin inline keyboards and callback-data constants."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

# --- Callback data ---------------------------------------------------------
CB_ADMIN_OPEN = "admin:open"
CB_ADMIN_REFRESH = "admin:refresh"
CB_ADMIN_CLOSE = "admin:close"
CB_ADMIN_BACK = "admin:back"

CB_ADMIN_USERS = "admin:users"
CB_ADMIN_USER_LOOKUP = "admin:user:lookup"
CB_ADMIN_USER_RECENT = "admin:user:recent"
CB_ADMIN_USER_BANNED = "admin:user:banned"
CB_ADMIN_USER_DETAIL = "admin:user:detail:"
CB_ADMIN_USER_BAN = "admin:user:ban:"
CB_ADMIN_USER_UNBAN = "admin:user:unban:"
CB_ADMIN_USER_HISTORY = "admin:user:history:"
CB_ADMIN_USER_PAUSE = "admin:user:pause:"

CB_ADMIN_ANALYTICS = "admin:analytics"
CB_ADMIN_EXPORT_CSV = "admin:analytics:csv"

CB_ADMIN_FEES = "admin:fees"
CB_ADMIN_FEE_SWAP = "admin:fee:swap"
CB_ADMIN_FEE_COPY = "admin:fee:copy"
CB_ADMIN_FEE_WALLET_SOL = "admin:fee:wallet:solana"
CB_ADMIN_FEE_WALLET_EVM = "admin:fee:wallet:evm"

CB_ADMIN_BROADCAST = "admin:broadcast"
CB_ADMIN_BCAST_NEW = "admin:bcast:new"
CB_ADMIN_BCAST_TEST = "admin:bcast:test"
CB_ADMIN_BCAST_HISTORY = "admin:bcast:history"
CB_ADMIN_BCAST_CONFIRM = "admin:bcast:confirm"
CB_ADMIN_BCAST_CANCEL = "admin:bcast:cancel"

CB_ADMIN_CONFIG = "admin:config"
CB_ADMIN_CFG_MAINTENANCE = "admin:cfg:maintenance"
CB_ADMIN_CFG_COPY = "admin:cfg:copy"
CB_ADMIN_CFG_SOLANA = "admin:cfg:solana"
CB_ADMIN_CFG_EVM = "admin:cfg:evm"
CB_ADMIN_CFG_LIMITS = "admin:cfg:limits"
CB_ADMIN_CFG_RPC = "admin:cfg:rpc"

CB_ADMIN_SECURITY = "admin:security"
CB_ADMIN_SEC_AUDIT = "admin:sec:audit"
CB_ADMIN_SEC_ERRORS = "admin:sec:errors"
CB_ADMIN_SEC_ADMINS = "admin:sec:admins"
CB_ADMIN_ADMIN_ADD = "admin:sec:admin:add"
CB_ADMIN_ADMIN_REMOVE = "admin:sec:admin:remove:"
CB_ADMIN_STATS = "admin:stats"
CB_ADMIN_MSG_USER = "admin:msg:user"


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def _back() -> list:
    return [_btn("⬅️ Back", CB_ADMIN_BACK)]


# --- Screens ---------------------------------------------------------------
def dashboard_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("👥 Users", CB_ADMIN_USERS), _btn("📊 Analytics & Volume", CB_ADMIN_ANALYTICS)],
        [_btn("💰 Fee & Treasury", CB_ADMIN_FEES), _btn("📢 Broadcast", CB_ADMIN_BROADCAST)],
        [_btn("⚙️ Bot Config", CB_ADMIN_CONFIG), _btn("🚨 Security & Logs", CB_ADMIN_SECURITY)],
        [_btn("🔄 Refresh", CB_ADMIN_REFRESH), _btn("❌ Close", CB_ADMIN_CLOSE)],
    ])


def users_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("🔍 Lookup User", CB_ADMIN_USER_LOOKUP), _btn("📋 Recent Users", CB_ADMIN_USER_RECENT)],
        [_btn("🚫 Banned List", CB_ADMIN_USER_BANNED)],
        _back(),
    ])


def user_detail_kb(user_id: int, banned: bool, copy_paused: bool) -> InlineKeyboardMarkup:
    ban_label = "✅ Unban User" if banned else "🚫 Ban User"
    ban_cb = CB_ADMIN_USER_UNBAN if banned else CB_ADMIN_USER_BAN
    pause_label = "▶️ Resume Copy-Trades" if copy_paused else "⏸️ Pause Copy-Trades"
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn(ban_label, f"{ban_cb}{user_id}"),
         _btn("📜 Trade History", f"{CB_ADMIN_USER_HISTORY}{user_id}")],
        [_btn(pause_label, f"{CB_ADMIN_USER_PAUSE}{user_id}")],
        _back(),
    ])


def fees_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("✏️ Set Swap Fee %", CB_ADMIN_FEE_SWAP), _btn("✏️ Set Copy Fee %", CB_ADMIN_FEE_COPY)],
        [_btn("🔑 Set SOL Fee Wallet", CB_ADMIN_FEE_WALLET_SOL),
         _btn("🔑 Set EVM Fee Wallet", CB_ADMIN_FEE_WALLET_EVM)],
        _back(),
    ])


def broadcast_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("📝 New Broadcast", CB_ADMIN_BCAST_NEW), _btn("🧪 Send Test to Me", CB_ADMIN_BCAST_TEST)],
        [_btn("📜 Past Broadcasts", CB_ADMIN_BCAST_HISTORY)],
        _back(),
    ])


def broadcast_preview_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("✅ Confirm & Send", CB_ADMIN_BCAST_CONFIRM)],
        [_btn("❌ Cancel", CB_ADMIN_BCAST_CANCEL)],
    ])


def config_kb(cfg: dict) -> InlineKeyboardMarkup:
    def flag(on: bool) -> str:
        return "🟢" if on else "🔴"

    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn(f"{'⏯️' if cfg['maintenance'] else '⏯️'} Maintenance {flag(cfg['maintenance'])}",
              CB_ADMIN_CFG_MAINTENANCE),
         _btn(f"⇄ Copy Trade {flag(cfg['copy'])}", CB_ADMIN_CFG_COPY)],
        [_btn(f"⛓️ Solana {flag(cfg['solana'])}", CB_ADMIN_CFG_SOLANA),
         _btn(f"⛓️ EVM {flag(cfg['evm'])}", CB_ADMIN_CFG_EVM)],
        [_btn("📏 Set Trade Limits", CB_ADMIN_CFG_LIMITS),
         _btn("🌐 Update RPC Endpoints", CB_ADMIN_CFG_RPC)],
        _back(),
    ])


def analytics_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("📥 Export CSV Report", CB_ADMIN_EXPORT_CSV), _btn("🔄 Refresh", CB_ADMIN_REFRESH)],
        _back(),
    ])


def security_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("📋 Full Audit Log", CB_ADMIN_SEC_AUDIT), _btn("⚠️ Error Logs", CB_ADMIN_SEC_ERRORS)],
        [_btn("➕ Manage Admins", CB_ADMIN_SEC_ADMINS)],
        _back(),
    ])


def manage_admins_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("➕ Add Admin", CB_ADMIN_ADMIN_ADD)],
        [_btn("➖ Remove Admin", f"{CB_ADMIN_ADMIN_REMOVE}list")],
        _back(),
    ])


def remove_admin_kb(admins: list) -> InlineKeyboardMarkup:
    rows = [[_btn(f"➖ {a['user_id']} ({a['role']})",
                  f"{CB_ADMIN_ADMIN_REMOVE}{a['user_id']}")] for a in admins]
    rows.append(_back())
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_to_admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("⬅️ Back", CB_ADMIN_BACK)],
    ])
