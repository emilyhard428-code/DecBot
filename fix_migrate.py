with open("C:/Users/Dayton/Desktop/STARTER/trading_bot/storage/database.py", "r", encoding="utf-8") as f:
    content = f.read()

old = '''if "created_at" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
        if "banned" not in cols:'''

new = '''if "created_at" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
        if "language_code" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN language_code TEXT")
        if "first_seen" not in cols:
            await self._conn.execute("ALTER TABLE users ADD COLUMN first_seen TEXT")
        if "banned" not in cols:'''

content = content.replace(old, new)

with open("C:/Users/Dayton/Desktop/STARTER/trading_bot/storage/database.py", "w", encoding="utf-8") as f:
    f.write(content)

print("Updated _migrate method")
