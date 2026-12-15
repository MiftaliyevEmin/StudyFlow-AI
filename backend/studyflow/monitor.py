"""Independent polling worker; it can alert even when the API process is down."""
import os,time,logging,argparse
from datetime import date
import httpx
from sqlalchemy import select,func,text
from .db import Session,Metric,Task,Alert,init_db,now
log=logging.getLogger('studyflow.monitor')

def snapshot(db):
    t=now()
    def agg(name,seconds,operation=func.sum):
        return db.scalar(select(operation(Metric.value)).where(Metric.name==name,Metric.created_at>=t-seconds)) or 0
    return {'server_errors_5m':int(agg('server_errors',300)), 'api_latency_ms_5m':round(agg('api_latency_ms',300,func.avg),1), 'api_requests_5m':int(agg('api_latency_ms',300,func.count)), 'ai_failures_10m':int(agg('ai_failures',600)), 'ai_requests_10m':int(agg('ai_requests',600)), 'ai_latency_ms_10m':round(agg('ai_latency_ms',600,func.avg),1),'overdue_tasks':db.scalar(select(func.count()).select_from(Task).where(Task.status=='open',Task.deadline<date.today().isoformat()))}

def rules(s):
    return [('server_errors_5m',s['server_errors_5m'],'>= 5 errors / 5 min',s['server_errors_5m']>=5),('api_latency_ms_5m',s['api_latency_ms_5m'],'> 3000 ms average / 5 min, >= 10 requests',s['api_requests_5m']>=10 and s['api_latency_ms_5m']>3000),('ai_failures_10m',s['ai_failures_10m'],'>= 3 failures / 10 min',s['ai_failures_10m']>=3),('overdue_tasks',s['overdue_tasks'],'>= 5 unfinished overdue tasks',s['overdue_tasks']>=5)]

ACTIONS={'server_errors_5m':'Check API logs and reproduce failing endpoint.','api_latency_ms_5m':'Inspect slow endpoints, DB queries and external service latency.','ai_failures_10m':'Check Gemini key, quota, model and response validation; use fallback.','overdue_tasks':'Review deadline workflow and notify project team without exposing student data.','backend_health':'Check API process, port and network; restart if necessary.','database_health':'Check database service, connectivity and credentials.'}
def telegram(message):
    token=os.getenv('TELEGRAM_BOT_TOKEN'); chat=os.getenv('TELEGRAM_CHAT_ID')
    if not token or not chat: log.warning('Telegram not configured: %s',message); return False
    try:
        response=httpx.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':message},timeout=10)
        ok=response.is_success and response.json().get('ok') is True
        if not ok: log.warning('Telegram delivery rejected: HTTP %s', response.status_code)
        return ok
    except Exception: log.warning('Telegram delivery failed'); return False

class Monitor:
    def __init__(self,send=telegram): self.send=send; self.active=set(); self.health_fail=0; self.db_fail=0
    def evaluate(self,metric,value,threshold,triggered):
        if not triggered: self.active.discard(metric); return
        if metric in self.active: return
        message=f'[StudyFlow ALERT]\nMetric: {metric}\nValue: {value}\nThreshold: {threshold}\nAction: {ACTIONS[metric]}'
        delivered=self.send(message); log.warning('%s | delivered=%s',message,delivered)
        try:
            with Session.begin() as db: db.add(Alert(metric=metric,value=value,threshold=threshold,message=message,delivered=delivered))
        except Exception: log.warning('Alert could not be stored; see worker logs')
        # Retry undelivered alerts at next poll if credentials are configured; avoid a log flood without keys.
        if delivered or not (os.getenv('TELEGRAM_BOT_TOKEN') and os.getenv('TELEGRAM_CHAT_ID')): self.active.add(metric)
    def poll(self):
        try:
            r=httpx.get(os.getenv('API_HEALTH_URL','http://127.0.0.1:8000/api/v1/health'),timeout=5)
            self.health_fail=0 if r.is_success else self.health_fail+1
        except Exception: self.health_fail+=1
        try:
            with Session() as db: db.execute(text('SELECT 1')); s=snapshot(db)
            self.db_fail=0
        except Exception: self.db_fail+=1; s=None
        self.evaluate('backend_health',self.health_fail,'>= 3 consecutive failed checks',self.health_fail>=3)
        self.evaluate('database_health',self.db_fail,'>= 2 consecutive failed checks',self.db_fail>=2)
        if s:
            for rule in rules(s): self.evaluate(*rule)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--once',action='store_true'); args=parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    # httpx INFO logs include the token in Telegram request URLs.
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)
    monitor=Monitor()
    try: init_db()
    except Exception: log.warning('Database not available at startup; continuing checks')
    while True:
        monitor.poll()
        if args.once: break
        time.sleep(max(5,int(os.getenv('MONITOR_INTERVAL_SECONDS','60'))))
if __name__=='__main__': main()
