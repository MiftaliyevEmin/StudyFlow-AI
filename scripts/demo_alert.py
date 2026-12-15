"""Trigger the real overdue-assignment threshold using clearly labeled demo tasks.
Run against a local demo server only. Delete the created tasks after the demo.
"""
import argparse, getpass
from datetime import date,timedelta
import httpx
p=argparse.ArgumentParser(); p.add_argument('--base-url',default='http://127.0.0.1:8000/api/v1'); p.add_argument('--cleanup',action='store_true'); args=p.parse_args()
if args.base_url not in ('http://127.0.0.1:8000/api/v1','http://localhost:8000/api/v1'): raise SystemExit('Local demo server only.')
with httpx.Client(base_url=args.base_url,timeout=15) as c:
    login=c.post('auth/login',json={'email':'alice@example.test','password':getpass.getpass('Alice demo password: ')}); login.raise_for_status(); c.headers['Authorization']='Bearer '+login.json()['data']['token']
    tasks=c.get('tasks',params={'perPage':100}); tasks.raise_for_status()
    for task in tasks.json()['data']:
        if task['title'].startswith('[ALERT DEMO] '): c.delete(f"tasks/{task['id']}").raise_for_status()
    if args.cleanup: print('Demo tasks removed.'); raise SystemExit(0)
    courses=c.get('courses'); courses.raise_for_status(); cid=courses.json()['data'][0]['id']
    for i in range(1,6):
        r=c.post('tasks',json={'title':f'[ALERT DEMO] Overdue task {i}','description':'Synthetic demonstration assignment','courseId':cid,'deadline':(date.today()-timedelta(days=1)).isoformat(),'priority':'high','status':'open'}); r.raise_for_status()
    print('Five real demo task records created. The worker evaluates overdue_tasks at the next poll. Check Telegram and admin monitoring. Run again with --cleanup after demo.')
