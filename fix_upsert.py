with open("C:/Users/Dayton/Desktop/STARTER/trading_bot/storage/database.py", "r", encoding="utf-8") as f:
    content = f.read()

old = '''async def upsert_user(self, user_id: int, username) -> None:
        await self._conn.execute(
            "INSERT INTO users(user_id, username, last_seen) VALUES (?,?,datetime('now')) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "username=COALESCE(excluded.username, users.username), "
            "last_seen=datetime('now')",
            (user_id, username),
        )
        await self._conn.commit()'''

new = '''async def upsert_user(self, user_id: int, username, language_code: str = None) -> None:
        await self._conn.execute(
            "INSERT INTO users(user_id, username, language_code, last_seen, first_seen) VALUES (?,?,?,datetime('now'),datetime('now')) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "username=COALESCE(excluded.username, users.username), "
            "language_code=COALESCE(excluded.language_code, users.language_code), "
            "last_seen=datetime('now')",
            (user_id, username, language_code),
        )
        await self._conn.commit()'''

content = content.replace(old, new)

with open("C:/Users/Dayton/Desktop/STARTER/trading_bot/storage/database.py", "w", encoding="utf-8") as f:
    f.write(content)

print("Updated upsert_user method")
