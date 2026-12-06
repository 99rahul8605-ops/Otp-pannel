import shutil, sys
p = "bot.py"
s = open(p, encoding="utf-8").read()
if "normalize_session_string" in s:
    print("Already patched."); sys.exit(0)
shutil.copy(p, p + ".bak")

def rep(old, new):
    global s
    if s.count(old) != 1:
        print("FAILED: pattern not found exactly once:\n", old[:90]); sys.exit(1)
    s = s.replace(old, new)

a = "from telethon.sessions import StringSession, SQLiteSession\n"
rep(a, a + "from session_utils import normalize_session_string, SessionFormatError\n")

rep('''        session_str = event.message.text.strip()
        state["session_str"] = session_str
        temp_client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
''', '''        try:
            session_str = normalize_session_string(event.message.text)  # Telethon or Pyrogram
        except SessionFormatError as e:
            await event.respond(f"❌ Invalid session string ({e}). Send a Telethon or Pyrogram string session.",
                                buttons=[[Button.inline("🔙 Cancel", b"admin", style="danger")]])
            user_states.pop(user_id, None)
            return
        state["session_str"] = session_str
        temp_client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
''')

rep('''    for idx, session_str in enumerate(session_lines, start=1):
        temp_client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
''', '''    for idx, session_str in enumerate(session_lines, start=1):
        try:
            session_str = normalize_session_string(session_str)  # Telethon or Pyrogram
        except SessionFormatError as e:
            failed += 1
            fail_reasons.append(f"Line {idx}: bad session format ({e})")
            continue
        temp_client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
''')

rep('''        session_str = (event.message.text or "").strip()
        if not session_str:
            await event.respond("❌ Empty session. Send a valid Telethon StringSession.")
            return
''', '''        try:
            session_str = normalize_session_string(event.message.text or "")  # Telethon or Pyrogram
        except SessionFormatError as e:
            await event.respond(f"❌ Invalid session ({e}). Send a valid Telethon or Pyrogram StringSession.")
            return
''')
open(p, "w", encoding="utf-8").write(s)
print("Patched OK (backup: bot.py.bak)")
