"""FSM states for admin conversations."""
from aiogram.fsm.state import State, StatesGroup


class AdminStates(StatesGroup):
    # user management
    lookup = State()          # awaiting id / @username / address

    # fees & treasury
    swap_fee = State()        # awaiting swap fee %
    copy_fee = State()        # awaiting copy-trade fee %
    sol_wallet = State()      # awaiting SOL treasury address
    evm_wallet = State()      # awaiting EVM treasury address

    # broadcast
    broadcast = State()       # awaiting broadcast content
    broadcast_preview = State()  # preview shown, awaiting confirm

    # bot config
    limits = State()          # awaiting "min_sol max_sol min_eth max_eth"
    sol_rpc = State()         # awaiting Solana RPC URL
    evm_rpc = State()         # awaiting EVM RPC URL

    # admin management
    add_admin = State()       # awaiting new admin user id
    
    # message a user
    message_user_lookup = State()   # awaiting username or user ID
    message_user_content = State()  # awaiting message text
