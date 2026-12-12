with open("C:/Users/Dayton/Desktop/STARTER/trading_bot/handlers/start.py", "r", encoding="utf-8") as f:
    content = f.read()

old = '''@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await db.get_or_create_user(message.from_user.id)
    await db.upsert_user(message.from_user.id, message.from_user.username)
    await message.answer(WELCOME, reply_markup=await _menu_kb(message.from_user.id))'''

new = '''@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await db.get_or_create_user(message.from_user.id)
    await db.upsert_user(message.from_user.id, message.from_user.username, message.from_user.language_code)
    await message.answer(WELCOME, reply_markup=await _menu_kb(message.from_user.id))'''

content = content.replace(old, new)

with open("C:/Users/Dayton/Desktop/STARTER/trading_bot/handlers/start.py", "w", encoding="utf-8") as f:
    f.write(content)

print("Updated cmd_start handler")
