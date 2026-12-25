"""All user-facing copy for the FOMO BOT.

Rendered with Telegram HTML parse mode (`<b>` / `<code>`), so dynamic values
must be HTML-safe. Addresses are base58/hex and never contain `<`, `>` or `&`.
"""
from trading_bot.config import Config

# Chain labels / native currency
CHAIN_LABEL = {"solana": "Solana", "evm": "EVM"}
CHAIN_CURRENCY = {"solana": "SOL", "evm": "ETH"}

# ---------------------------------------------------------------------------
# Screen A — /start & Main Menu
# ---------------------------------------------------------------------------
def welcome_text(username: str = None) -> str:
    name = f"@{username}" if username else "there"
    return (
        f"👋 Hey {name}, I'm Fomo, your trading bot!\n\n"
        "Good to have you here. Here's what we can do together:\n\n"
        "⚡ Trade your way across Solana and EVM chains.\n"
        "🪞 Copy trading: pick a wallet to follow, and I'll mirror its moves.\n\n"
        "🔐 Before you hand me any keys\n"
        "Your private key is encrypted at rest, but importing any key always carries risk. "
        "Only import wallets you're comfortable dedicating to me. Your life savings deserve their own home. 🏠\n\n"
        f"The chart won't wait, {name}. What's your first move? 👇"
    )

NEXT_PROMPT = "What would you like to do next?"

CANCELED = "Canceled. What would you like to do next?"

# ---------------------------------------------------------------------------
# Screen B — Buy: chain selection
# ---------------------------------------------------------------------------
BUY_CHAIN_PROMPT = "Which chain do you want to buy on?"
SELL_CHAIN_PROMPT = "Which chain do you want to sell on?"


def buy_mint_prompt(chain: str) -> str:
    return f"Send the <b>token mint address</b> you want to buy on {CHAIN_LABEL[chain]}."


def sell_token_prompt(chain: str) -> str:
    return f"Send the <b>token mint address</b> / position you want to sell on {CHAIN_LABEL[chain]}."


def buy_amount_prompt(chain: str) -> str:
    currency = CHAIN_CURRENCY[chain]
    return f"How much <b>{currency}</b> do you want to spend? Send a number (e.g. 0.1)."


def sell_amount_prompt(chain: str) -> str:
    return (
        f"What <b>% of your position</b> do you want to sell on {CHAIN_LABEL[chain]}? "
        "Send a number between 1 and 100."
    )

EXECUTING_BUY = "⏳ Executing buy..."
EXECUTING_SELL = "⏳ Executing sell..."

INVALID_AMOUNT = "Please send a number greater than 0 (e.g. 0.1)."
INVALID_PERCENT = "Please send a number between 1 and 100."
INVALID_MINT = "That doesn't look like a valid token address. Please send the token mint address."


def buy_success(chain: str, mint: str, amount: float, wallet: dict) -> str:
    return (
        f"✅ <b>Buy executed</b> on {CHAIN_LABEL[chain]}!\n\n"
        f"Token: <code>{mint}</code>\n"
        f"Spent: {amount} {CHAIN_CURRENCY[chain]}\n"
        f"Wallet: <code>{wallet['address']}</code>\n\n"
        "This is a simulated execution — wire a live DEX/RPC service to trade for real."
    )


def sell_success(chain: str, token: str, percent: float, wallet: dict) -> str:
    return (
        f"✅ <b>Sell executed</b> on {CHAIN_LABEL[chain]}!\n\n"
        f"Token: <code>{token}</code>\n"
        f"Sold: {percent}% of position\n"
        f"Wallet: <code>{wallet['address']}</code>\n\n"
        "This is a simulated execution — wire a live DEX/RPC service to trade for real."
    )

# ---------------------------------------------------------------------------
# Screen E — Empty wallets state
# ---------------------------------------------------------------------------
WALLETS_EMPTY = (
    "<b>👛 Your Wallets</b>\n\n"
    "No wallets imported yet."
)

# ---------------------------------------------------------------------------
# Screen F — Wallet import
# ---------------------------------------------------------------------------
IMPORT_PROMPT = (
    "<b>🔑 Import Wallet</b>\n\n"
    "Enter your 12-key recovery phrase or private key to proceed.\n\n"
    "<b>🔒 Security Notice</b>\n"
    "Your seed phrase is 100% safe — our bot does not collect or store your private "
    "keys or seed phrase. All actions are non-custodial and fully under your control.\n\n"
    "Send <code>/cancel</code> to abort."
)

IMPORT_INVALID = (
    "That doesn't look like a valid 12-word recovery phrase or private key. "
    "Please try again, or send <code>/cancel</code>."
)


def import_success(chain: str, address: str) -> str:
    return (
        f"✅ <b>{CHAIN_LABEL[chain]} wallet imported</b>\n"
        f"Address: <code>{address}</code>\n\n"
        "Your recovery phrase was used to derive your wallet. The message containing it was deleted."
    )

# ---------------------------------------------------------------------------
# Screen G — Wallet view
# ---------------------------------------------------------------------------
def wallet_view(chain: str, address: str, balance: str) -> str:
    return (
        "<b>👛 Your Wallets</b>\n\n"
        f"Chain: {CHAIN_LABEL[chain]} ({CHAIN_CURRENCY[chain]})\n"
        f"Address: <code>{address}</code>\n"
        f"Balance: {balance}"
    )

WALLET_REMOVED = "🗑️ Wallet removed."

# ---------------------------------------------------------------------------
# Copy trading
# ---------------------------------------------------------------------------
COPY_EMPTY = (
    "<b>⇄ Copy Trade</b>\n\n"
    "No target wallets yet. Add a wallet to mirror its trades."
)


def copy_view(targets: list, cfg: Config) -> str:
    lines = ["<b>⇄ Copy Trade</b>", ""]
    if not targets:
        lines.append("No target wallets yet. Add a wallet to mirror its trades.")
    else:
        for t in targets:
            status = "🟢 active" if t["active"] else "⚪ paused"
            lines.append(f"• <code>{t['address']}</code> — {status}")
        lines.append("")
        lines.append("Rules: buy amount = "
                     f"{cfg.default_buy_amount} | slippage = {cfg.default_slippage * 100:.1f}% | "
                     "⚠️ Minimum buy amount = 2 SOL")
    return "\n".join(lines)

COPY_ADD_PROMPT = (
    "Send the <b>target wallet address</b> you want to mirror. "
    "Send <code>/cancel</code> to abort."
)
COPY_ADD_INVALID = "That doesn't look like a valid wallet address. Please try again."

COPY_RULES_PROMPT = (
    "⚙️ <b>Copy Trade Rules</b>\n\n"
    "📋 <b>Current Rules:</b>\n"
    "• Buy amount: <b>{buy_amount} {currency}</b>\n"
    "• Slippage: <b>{slippage}%</b>\n\n"
    "⚠️ <b>Requirements:</b>\n"
    "• Minimum buy amount: <b>2 SOL</b> (Solana)\n"
    "• Must have wallet imported for the target chain\n\n"
    "Adjust rules below:"
)
COPY_RULE_AMOUNT_PROMPT = "Send the default <b>buy amount</b> for copy trades (e.g. 0.1)."
COPY_RULE_SLIPPAGE_PROMPT = "Send the <b>slippage</b> % for copy trades (e.g. 5)."

# ---------------------------------------------------------------------------
# PnL
# ---------------------------------------------------------------------------
def pnl_view() -> str:
    return (
        "<b>📊 PnL</b>\n\n"
        "Realized PnL: <code>0.00 SOL</code>\n"
        "Unrealized PnL: <code>0.00 SOL</code>\n"
        "Open positions: <code>0</code>\n\n"
        "Live PnL tracking will appear here once trading is wired to real RPC data."
    )

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def settings_view(s: dict) -> str:
    return (
        "<b>⚙️ Settings</b>\n\n"
        f"Slippage: <code>{s['slippage'] * 100:.1f}%</code>\n"
        f"Priority fee: <code>{s['priority_fee']}</code>\n"
        f"Gas: <code>{s['gas']}</code>\n"
        f"Default buy amount: <code>{s['default_buy_amount']}</code>"
    )

SETTINGS_VALUE_PROMPT = "Send the new value (a number) or <code>/cancel</code> to abort."

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
HELP = (
    "<b>ℹ️ Help</b>\n\n"
    "<b>Commands</b>\n"
    "• <code>/start</code> — show the main menu\n"
    "• <code>/cancel</code> — abort the current prompt\n\n"
    "<b>How trading works</b>\n"
    "Pick <b>Buy</b> or <b>Sell</b>, choose a chain (Solana/EVM), send the token "
    "mint address and an amount. The bot executes via your imported wallet.\n\n"
    "<b>Copy trading</b>\n"
    "Add target wallets under <b>Copy Trade</b>; the bot mirrors their trades using "
    "your configured buy amount and slippage.\n\n"
    "<b>Security</b>\n"
    "Your private key is encrypted at rest and the message containing your seed "
    "phrase is deleted immediately. All actions are non-custodial. Only import "
    "wallets you're comfortable dedicating to this bot."
)
