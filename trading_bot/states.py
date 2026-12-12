"""FSM states for every multi-step conversation flow."""
from aiogram.fsm.state import State, StatesGroup


class BuyStates(StatesGroup):
    chain = State()   # awaiting chain selection (callback)
    mint = State()    # awaiting token mint / contract address
    amount = State()  # awaiting spend amount


class SellStates(StatesGroup):
    chain = State()   # awaiting chain selection (callback)
    token = State()   # awaiting token / position
    amount = State()  # awaiting sell percentage / amount


class ImportWalletStates(StatesGroup):
    secret = State()  # awaiting 12-word phrase / private key


class ReplaceWalletStates(StatesGroup):
    secret = State()  # awaiting new key for an existing wallet


class CopyTradeStates(StatesGroup):
    address = State()  # awaiting target wallet address
    amount = State()   # awaiting buy amount rule
    slippage = State() # awaiting slippage rule


class SettingsStates(StatesGroup):
    value = State()    # awaiting numeric value for the chosen setting
