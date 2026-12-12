# Simple approach - read the file and replace the broken parts
with open('C:/Users/Dayton/Desktop/STARTER/trading_bot/admin/texts.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the sol_line - the file has literal backslash-n in the string
content = content.replace(
    \"sol_line = f\\\"{sol['address']} ({sol['balance']})\\\" if sol else \\\"none\\\"\",
    \"sol_line = f\\\"{sol['address']}\ ({sol['balance']})\\\" if sol else \\\"
one\\\"\"
)

# Fix the evm_line
content = content.replace(
    \"evm_line = f\\\"{evm['address']} ({evm['balance']})\\\" if evm else \\\"none\\\"\",
    \"evm_line = f\\\"{evm['address']}\ ({evm['balance']})\\\" if evm else \\\"
one\\\"\"
)

# Fix the ID line
content = content.replace(
    \"f\\\"**ID:** \\ ({uname})\\n\\\"\",
    \"f\\\"**ID:** {user['user_id']}\ ({uname})\\n\\\"\"
)

# Fix the Total Trades line
content = content.replace(
    \"f\\\"**Total Trades:** \\ | **Volume:** \\\\n\\\"\",
    \"f\\\"**Total Trades:** {info['trades']}\ | **Volume:** {info['volume']:.4f}\\n\\\"\"
)

# Fix the Active Copy-Trades line
content = content.replace(
    \"f\\\"**Active Copy-Trades:** \\\"\\\"\",
    \"f\\\"**Active Copy-Trades:** {info['copy_targets']}\\\\"\"
)

with open('C:/Users/Dayton/Desktop/STARTER/trading_bot/admin/texts.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Fixed backticks in user_detail function')
