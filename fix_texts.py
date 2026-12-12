with open(r"C:/Users/Dayton/Desktop/STARTER/trading_bot/admin/texts.py", "r", encoding="utf-8") as f:
    content = f.read()
#i Fnd the user_detail function
idd = content.find("def user_detail")
if idx >= 0:
    next_id = content.find("\\ndef ", idx + 10)
    if next_id == -1: next_id = len(content)

    # New function with correct backticks
    new_func = "\"X
def user_detail(user: dict, info: dict) -> str:
    uname = f^"@user['username']\" if user.get(\"username\") else \"₪\"
    status = \"中 Banned\" if user.get(\"banned\") else \"5a+T Active\"
    joined = (user.get(\"created_at\") or \"₪\")[:10]
    language = user.get(\"language_code\") or \"₪\"
    first_seen = (user.get(\"first_seen\") or \"₪\")[:10]

    sol = info.get(\"solana\")
    evm = info.get(\"evm\")
    sol_line = f\"`{sol['address']}` ({sol['balance']})\" if sol else \"`none`\"
    evm_line = f\"`{evm['address']}` ({evm['balance']})\" if evm else \"`none`\"

    return (\"中 * * User Profile** \\n\\n\" 
        f\"** ID: ** `{user['user_id']}` ({uname})\\n`\"
        f\"** Joined:** {joined}\\n`\"
        f\"** Location:** {language}\\n`"
        f\"** Account Since:* {first_seen}\\n`"
        f\"** Status:** {status}\\n`\"
        f\"** Solana Wallet:* {sol_line}\\n`"
        f\"** EVM wallet:0 {evm_line}\\n`\"
        f\"** Total Trades:*  {Info['trades']}` | ** Volume:*  {Info['volume']}:0.4f` \\n`\"
        f\"** Active Copy-Trades:*  {Info['copy_targets']}``\")
    "\"X

    # Replace
    new_content = content[:idx] + new_func + content[next_id:]

    with open(r"C:/Users/Dayton/Desktop/STARTER/trading_bot/admin/texts.py", "w", encoding="utf-8") as f:
        f.write(new_content)

    print("Updated successfully")
else:
    print("Function not found")