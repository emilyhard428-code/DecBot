with open('C:/Users/Dayton/Desktop/STARTER/trading_bot/middlewares/activity.py', 'r', encoding='utf-8') as f:
    content = f.read()

old = '''        # Track the user (id + latest username) for the /users command.
        try:
            await db.upsert_user(user.id, user.username)
        except Exception:
            pass

        header = f"👤 User {user.id}"
        if user.username:
            header += f" (@{user.username})"
        if user.full_name:
            header += f" — {user.full_name}"'''

new = '''        # Track the user (id + latest username) for the /users command.
        try:
            await db.upsert_user(user.id, user.username, user.language_code)
        except Exception:
            pass

        # Get user info from DB to include location and account year
        user_info = await db.get_user(user.id)
        is_new_user = user_info and user_info.get("first_seen") and user_info.get("created_at") == user_info.get("first_seen")

        header = f"👤 User {user.id}"
        if user.username:
            header += f" (@{user.username})"
        if user.full_name:
            header += f" — {user.full_name}"
        if user_info and user_info.get("language_code"):
            header += f" | 🌍 {user_info['language_code']}"
        if user_info and user_info.get("first_seen"):
            header += f" | 📅 Since {user_info['first_seen'][:10]}"
        if is_new_user:
            header += " 🌟 NEW USER"'''

content = content.replace(old, new)

with open('C:/Users/Dayton/Desktop/STARTER/trading_bot/middlewares/activity.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated activity middleware')
