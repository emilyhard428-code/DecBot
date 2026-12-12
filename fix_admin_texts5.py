with open('C:/Users/Dayton/Desktop/STARTER/trading_bot/admin/texts.py', 'r', encoding='utf-8') as f:
    content = f.read()

old = '''def user_detail(user: dict, info: dict) -> str:
    uname = f\"@{user['username']}\" if user.get(\"username\") else \"—\"
    status = \"🔴 Banned\" if user.get(\"banned\") else \"🟢 Active\"
    joined = (user.get(\"created_at\") or \"—\")[:10]

    sol = info.get(\"solana\")
    evm = info.get(\"evm\")
    sol_line = f\"{sol['address']} ({sol['balance']})\" if sol else \"
one\"
    evm_line = f\"{evm['address']} ({evm['balance']})\" if evm else \"
one\"

    return (
        \"👤 **User Profile**\\n\\n\"
        f\"**ID:** \\ ({uname})\\n\"
        f\"**Joined:** {joined}\\n\"
        f\"**Status:** {status}\\n\"
        f\"**Solana Wallet:** {sol_line}\\n\"
        f\"**EVM Wallet:** {evm_line}\\n\"
        f\"**Total Trades:** \\ | **Volume:** \\\\n\"
        f\"**Active Copy-Trades:** \\\"
    )'''

# Use the exact content from the file
old = '''def user_detail(user: dict, info: dict) -> str:
    uname = f\"@{user['username']}\" if user.get(\"username\") else \"—\"
    status = \"🔴 Banned\" if user.get(\"banned\") else \"🟢 Active\"
    joined = (user.get(\"created_at\") or \"—\")[:10]

    sol = info.get(\"solana\")
    evm = info.get(\"evm\")
    sol_line = f\"{sol['address']} ({sol['balance']})\" if sol else \"
one\"
    evm_line = f\"{evm['address']} ({evm['balance']})\" if evm else \"
one\"

    return (
        \"👤 **User Profile**\\n\\n\"
        f\"**ID:** \\ ({uname})\\n\"
        f\"**Joined:** {joined}\\n\"
        f\"**Status:** {status}\\n\"
        f\"**Solana Wallet:** {sol_line}\\n\"
        f\"**EVM Wallet:** {evm_line}\\n\"
        f\"**Total Trades:** \\ | **Volume:** \\\\n\"
        f\"**Active Copy-Trades:** \\\"
    )'''

# Get the actual content from the file
import re
match = re.search(r'def user_detail\(.*?\n\n', content, re.DOTALL)
if match:
    print('Found function start')
    # Get the full function
    start = match.start()
    next_func = content.find('\ndef ', start + 10)
    if next_func == -1:
        next_func = len(content)
    actual_old = content[start:next_func]
    print('Actual old content:')
    print(repr(actual_old))
else:
    print('Function not found')
