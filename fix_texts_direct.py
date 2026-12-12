with open('C:/Users/Dayton/Desktop/STARTER/trading_bot/admin/texts.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the exact position of user_detail
idx = content.find('def user_detail')
if idx >= 0:
    # Get the full function - find the next function definition
    next_idx = content.find('\ndef ', idx + 10)
    if next_idx == -1:
        next_idx = len(content)
    
    # The exact old content
    old = content[idx:next_idx]
    
    # Create new content
    new = '''def user_detail(user: dict, info: dict) -> str:
    uname = f\"@{user['username']}\" if user.get(\"username\") else \"—\"
    status = \"🔴 Banned\" if user.get(\"banned\") else \"🟢 Active\"
    joined = (user.get(\"created_at\") or \"—\")[:10]
    language = user.get(\"language_code\") or \"—\"
    first_seen = (user.get(\"first_seen\") or \"—\")[:10]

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
        f\"**Location:** {language}\\n\"
        f\"**Account Since:** {first_seen}\\n\"
        f\"**Status:** {status}\\n\"
        f\"**Solana Wallet:** {sol_line}\\n\"
        f\"**EVM Wallet:** {evm_line}\\n\"
        f\"**Total Trades:** \\ | **Volume:** \\\\n\"
        f\"**Active Copy-Trades:** \\\"
    )'''
    
    # Replace
    new_content = content[:idx] + new + content[next_idx:]
    
    with open('C:/Users/Dayton/Desktop/STARTER/trading_bot/admin/texts.py', 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print('Updated admin texts.py user_detail function')
else:
    print('Function not found')
