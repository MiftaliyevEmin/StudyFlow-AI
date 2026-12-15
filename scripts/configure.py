"""Interactive local-only settings. Never prints credentials."""
from pathlib import Path
from getpass import getpass
import secrets, re
import httpx
from dotenv import dotenv_values, set_key
root=Path(__file__).resolve().parents[1]; path=root/'.env'
if not path.exists(): path.write_text((root/'.env.example').read_text(),encoding='utf-8')
values=dotenv_values(path)
def put(key,value):
    set_key(str(path),key,value,quote_mode='always'); values[key]=value
if not values.get('JWT_SECRET'): put('JWT_SECRET',secrets.token_hex(32))
if not values.get('POSTGRES_PASSWORD') or values['POSTGRES_PASSWORD']=='change_this_local_password': put('POSTGRES_PASSWORD',secrets.token_hex(24))
for key in ('GEMINI_API_KEY','TELEGRAM_BOT_TOKEN'):
    if values.get(key):
        print(f'{key}: already configured (hidden).')
        if input(f'Replace {key}? [y/N]: ').strip().lower() not in ('y','yes','н','да'): continue
    value=getpass(f'{key} (Enter to skip): ').strip()
    if value: put(key,value)
if values.get('TELEGRAM_CHAT_ID') and not re.fullmatch(r'-?\d+', values['TELEGRAM_CHAT_ID'].strip()):
    print('Invalid Telegram chat ID: enter a numeric private/group ID, not the bot username.')
    put('TELEGRAM_CHAT_ID','')
if values.get('TELEGRAM_BOT_TOKEN') and not values.get('TELEGRAM_CHAT_ID'):
    print('Open your bot in Telegram and send /start, or send a command in your demo group.')
    input('Press Enter after sending the message...')
    try:
        response=httpx.get('https://api.telegram.org/bot'+values['TELEGRAM_BOT_TOKEN']+'/getUpdates',timeout=15)
        response.raise_for_status(); data=response.json(); chats={}
        for item in data.get('result',[]):
            msg=item.get('message') or item.get('channel_post') or {}; chat=msg.get('chat',{})
            if 'id' in chat: chats[str(chat['id'])]=chat.get('title') or chat.get('type','chat')
        for i,(cid,title) in enumerate(chats.items(),1): print(f'{i}. {title} ({cid})')
        if chats:
            choice=input('Choose chat number (Enter to skip): ').strip()
            if choice.isdigit() and 1<=int(choice)<=len(chats): put('TELEGRAM_CHAT_ID',list(chats)[int(choice)-1])
    except Exception: print('Could not fetch Telegram updates; check token, connection or webhook.')
    if not values.get('TELEGRAM_CHAT_ID'):
        cid=input('Enter numeric chat ID manually (or Enter to skip): ').strip()
        if re.fullmatch(r'-?\d+',cid): put('TELEGRAM_CHAT_ID',cid)
# Shorten only for the classroom demo; normal proposal interval is 60 s.
if input('Use 10-second monitoring interval for demo? [Y/n]: ').strip().lower()!='n': put('MONITOR_INTERVAL_SECONDS','10')
print('Settings saved locally. Do not commit .env.')
