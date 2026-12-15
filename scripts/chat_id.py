"""Get chat IDs from Telegram updates, without printing or storing the bot token."""
import os, getpass, httpx
from dotenv import load_dotenv
from pathlib import Path
load_dotenv(Path(__file__).resolve().parents[1]/'.env')
token=os.getenv('TELEGRAM_BOT_TOKEN') or getpass.getpass('Bot token: ')
try:
    r=httpx.get(f'https://api.telegram.org/bot{token}/getUpdates',timeout=15); r.raise_for_status(); response=r.json()
except Exception: raise SystemExit('Unable to read Telegram updates. Check token, internet, and webhook configuration.')
for update in response.get('result',[]):
    msg=update.get('message') or update.get('channel_post') or {}; chat=msg.get('chat',{})
    if 'id' in chat: print(chat['id'],chat.get('title') or chat.get('type'))
if not response.get('result'): print('Send /start to the bot or mention it in your demo group, then try again.')
