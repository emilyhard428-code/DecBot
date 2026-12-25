"""Inline keyboard builders and callback-data constants."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from trading_bot.admin.menus import (
    CB_ADMIN_OPEN,
    CB_ADMIN_USERS,
    CB_ADMIN_BROADCAST,
    CB_ADMIN_CONFIG,
    CB_ADMIN_FEES,
    CB_ADMIN_SEC_ADMINS,
    CB_ADMIN_SEC_ERRORS,
)

# --- Callback data ---------------------------------------------------------
CB_MAIN_BUY = "main:buy"
CB_MAIN_SELL = "main:sell"
CB_MAIN_WALLET = "main:wallet"
CB_MAIN_COPY = "main:copy"
CB_MAIN_PNL = "main:pnl"
CB_MAIN_SETTINGS = "main:settings"
CB_MAIN_HELP = "main:help"
CB_BACK_MAIN = "back:main"

CB_BUY_CHAIN_SOL = "buy:chain:solana"
CB_BUY_CHAIN_EVM = "buy:chain:evm"
CB_SELL_CHAIN_SOL = "sell:chain:solana"
CB_SELL_CHAIN_EVM = "sell:chain:evm"

CB_WALLET_IMPORT_SOL = "wallet:import:solana"
CB_WALLET_IMPORT_EVM = "wallet:import:evm"
CB_WALLET_REPLACE_SOL = "wallet:replace:solana"
CB_WALLET_REPLACE_EVM = "wallet:replace:evm"
CB_WALLET_REMOVE_SOL = "wallet:remove:solana"
CB_WALLET_REMOVE_EVM = "wallet:remove:evm"

CB_COPY_ADD = "copy:add"
CB_COPY_RULES = "copy:rules"
CB_COPY_RULE_AMOUNT = "copy:rule:amount"
CB_COPY_RULE_SLIPPAGE = "copy:rule:slippage"
CB_COPY_BACK = "copy:back"
CB_COPY_TOGGLE_PREFIX = "copy:toggle:"

CB_SETTINGS_SLIPPAGE = "settings:slippage"
CB_SETTINGS_FEE = "settings:fee"
CB_SETTINGS_GAS = "settings:gas"
CB_SETTINGS_DEFAULT = "settings:default"
CB_SETTINGS_BACK = "settings:back"


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


# --- Builders --------------------------------------------------------------
def main_menu_kb(is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [_btn("💰 Buy", CB_MAIN_BUY), _btn("💸 Sell", CB_MAIN_SELL)],
        [_btn("👛 Wallet", CB_MAIN_WALLET), _btn("⇄ Copy Trade", CB_MAIN_COPY)],
        [_btn("📊 PnL", CB_MAIN_PNL), _btn("⚙️ Settings", CB_MAIN_SETTINGS)],
        [_btn("ℹ️ Help", CB_MAIN_HELP)],
    ]
    if is_admin:
        rows.append([_btn("🛡️ Admin", CB_ADMIN_OPEN)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def chain_selection_kb(prefix: str) -> InlineKeyboardMarkup:
    """Chain selector used by both Buy and Sell flows."""
    sol = CB_BUY_CHAIN_SOL if prefix == "buy" else CB_SELL_CHAIN_SOL
    evm = CB_BUY_CHAIN_EVM if prefix == "buy" else CB_SELL_CHAIN_EVM
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("Solana", sol), _btn("EVM", evm)],
        [_btn("⬅️ Back", CB_BACK_MAIN)],
    ])


def wallets_empty_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("+ Import Solana Key", CB_WALLET_IMPORT_SOL)],
        [_btn("+ Import EVM Key", CB_WALLET_IMPORT_EVM)],
        [_btn("⬅️ Back", CB_BACK_MAIN)],
    ])


def wallet_view_kb(chain: str) -> InlineKeyboardMarkup:
    if chain == "solana":
        rows = [
            [_btn("🔑 Replace Solana Key", CB_WALLET_REPLACE_SOL)],
            [_btn("+ Import EVM Key", CB_WALLET_IMPORT_EVM)],
            [_btn("🗑️ Remove Solana Wallet", CB_WALLET_REMOVE_SOL)],
            [_btn("⬅️ Back", CB_BACK_MAIN)],
        ]
    else:
        rows = [
            [_btn("🔑 Replace EVM Key", CB_WALLET_REPLACE_EVM)],
            [_btn("+ Import Solana Key", CB_WALLET_IMPORT_SOL)],
            [_btn("🗑️ Remove EVM Wallet", CB_WALLET_REMOVE_EVM)],
            [_btn("⬅️ Back", CB_BACK_MAIN)],
        ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def copy_kb(targets: list) -> InlineKeyboardMarkup:
    rows = []
    for t in targets:
        label = "⏸️ Pause" if t["active"] else "▶️ Resume"
        rows.append([_btn(f"{label} {t['address'][:6]}…", f"{CB_COPY_TOGGLE_PREFIX}{t['id']}")])
    rows.append([_btn("+ Add Target Wallet", CB_COPY_ADD)])
    rows.append([_btn("⚙️ Rules", CB_COPY_RULES)])
    rows.append([_btn("⬅️ Back", CB_BACK_MAIN)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def copy_rules_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("Buy amount", CB_COPY_RULE_AMOUNT), _btn("Slippage", CB_COPY_RULE_SLIPPAGE)],
        [_btn("⬅️ Back", CB_COPY_BACK)],
    ])


def back_only_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("⬅️ Back", CB_BACK_MAIN)],
    ])


def ca_group_kb(bot_username: str, chain: str, address: str) -> InlineKeyboardMarkup:
    """Keyboard for group CA detection — deep link to trade in private."""
    deep_link = f"https://t.me/{bot_username}?start=buy_{chain}_{address}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Trade in private", url=deep_link)],
    ])


def settings_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("Slippage", CB_SETTINGS_SLIPPAGE), _btn("Priority fee", CB_SETTINGS_FEE)],
        [_btn("Gas", CB_SETTINGS_GAS), _btn("Default buy", CB_SETTINGS_DEFAULT)],
        [_btn("⬅️ Back", CB_BACK_MAIN)],
    ])
def buildAdminMenu() -> InlineKeyboardMarkup:
    """Admin-only main menu. Shown instead of the user menu when an admin
    opens /start or the main menu. Contains only admin/management functions
    — no trading features."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("📊 Bot Stats", "admin:stats")],
        [_btn("👥 User Management", CB_ADMIN_USERS)],
        [_btn("📢 Broadcast Message", CB_ADMIN_BROADCAST)],
        [_btn("✉️ Message a User", "admin:msg:user")],
        [_btn("⚙️ Bot Settings", CB_ADMIN_CONFIG)],
        [_btn("💰 Revenue/Fees Dashboard", CB_ADMIN_FEES)],
        [_btn("🔑 Admin Management", CB_ADMIN_SEC_ADMINS)],
        [_btn("🧾 Logs / Error Reports", CB_ADMIN_SEC_ERRORS)],
    ])

