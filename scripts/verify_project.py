"""Run on the local classroom demo only. Produces a secret-free evidence report."""
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
import os, sys, time, json, subprocess, re, hashlib
import httpx
from dotenv import dotenv_values
root=Path(__file__).resolve().parents[1]; os.chdir(root)
report=root/'VERIFICATION_REPORT.txt'; lines=[]
mode=(root/'.studyflow-mode').read_text().strip() if (root/'.studyflow-mode').exists() else 'local'
config=dotenv_values(root/'.env')
offline='--offline' in sys.argv
if offline: report=root/'VERIFICATION_OFFLINE.txt'
secrets=[str(config.get(k,'')) for k in ('JWT_SECRET','GEMINI_API_KEY','TELEGRAM_BOT_TOKEN','POSTGRES_PASSWORD','TELEGRAM_CHAT_ID') if config.get(k)]
def add(s):
    s=str(s)
    for secret in secrets:
        if len(secret)>=6: s=s.replace(secret,'[REDACTED]')
    print(s,flush=True); lines.append(s); report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
def run(args,timeout=180):
    try:
        r=subprocess.run(args,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=timeout)
        return r.returncode,r.stdout
    except (OSError,subprocess.TimeoutExpired) as e: return -1,type(e).__name__
def runtime(args,timeout=180):
    return run(['docker','compose','exec','-T','api','python',*args] if mode=='docker' else [sys.executable,*args],timeout)
add('StudyFlow AI — Verification report'); add(datetime.now(timezone.utc).isoformat()); add(f'Startup mode: {mode}')
rc,out=run([sys.executable,'-m','pytest','-q','backend/tests'],180)
cleanup_failed=any(marker in out for marker in ('PermissionError:', 'Test database cleanup FAILED', 'Exception ignored in:'))
add('AUTOMATED TESTS (isolated SQLite): '+('PASS' if rc==0 and not cleanup_failed else 'FAIL / cleanup or test error')); add(out.strip() or '(no test output)')
rc,out=runtime(['-c','from studyflow.db import engine; from sqlalchemy import text; c=engine.connect(); c.execute(text("SELECT 1")); print(engine.dialect.name); c.close()'])
add('DATABASE: '+(out.strip().splitlines()[-1]+' SELECT 1 PASS' if rc==0 and out.strip() else 'FAIL / not verified'))
def verify_frontend():
    front=root/'frontend'
    js=(front/'vendor/react.production.min.js').read_text(encoding='utf-8')
    css=(front/'src/tailwind.css').read_text(encoding='utf-8')
    react_ok='18.3.1' in js
    required={'.flex':'display:flex','.flex-wrap':'flex-wrap:wrap','.gap-2':'gap:.5rem','.w-full':'width:100%'}
    normalized=re.sub(r'\s+','',css).replace('0.5rem','.5rem')
    utilities=all(re.search(re.escape(sel)+r'\{[^}]*'+re.escape(prop),normalized) for sel,prop in required.items())
    # The offline fallback has the same utility classes; it is not compiler evidence.
    fallback='offline equivalents' in css.lower()
    info_path=front/'build-info.json'
    if info_path.exists():
        info=json.loads(info_path.read_text(encoding='utf-8'))
        paths=('src/tailwind.css','src/tailwind.input.css','src/app.js','tailwind.config.js','vendor/react.production.min.js','vendor/react-dom.production.min.js')
        hashes_ok=all(info.get('files',{}).get(p)==hashlib.sha256((front/p).read_bytes()).hexdigest() for p in paths)
        if hashes_ok and utilities and not fallback and info.get('tailwind')=='3.4.17' and info.get('react')=='18.3.1' and react_ok:
            return 'React 18.3.1 PASS; Tailwind 3.4.17 compiled utilities PASS (build hashes match)'
        return 'FAIL / stale or inconsistent frontend build; run FIX_FRONTEND.cmd'
    return ('React 18.3.1 found' if react_ok else 'React 18.3.1 not detected')+'; '+('offline CSS fallback' if fallback else 'Tailwind build metadata missing')+'; run FIX_FRONTEND.cmd'
try: add('FRONTEND BUILD FILES: '+verify_frontend())
except Exception as e: add('FRONTEND BUILD FILES: FAIL ('+type(e).__name__+')')
if offline: add('LIVE GEMINI: SKIPPED (offline verification requested).')
elif config.get('GEMINI_API_KEY'):
    rc,out=runtime(['scripts/live_ai_eval.py'],180)
    try:
        result=json.loads(out[out.index('{'):]); add(f"LIVE GEMINI: {result['valid_live_gemini_outputs']}/{result['cases']} schema-valid live outputs; rate {result['live_valid_output_rate']:.0%}; mean {result['mean_latency_ms']} ms (all attempts including fallback).")
        for row in result['results']: add(f"  {row['kind']} / budget {row['minutes_budget']}: {row['source']}, {row['latency_ms']} ms")
        add(result['limitation'])
    except Exception: add('LIVE GEMINI: FAILED / no parseable results; verify key, model and network.')
else: add('LIVE GEMINI: SKIPPED (key not configured).')
try:
    with httpx.Client(base_url='http://127.0.0.1:8000/api/v1/',timeout=15) as c:
        def req(method,path,**kw):
            r=c.request(method,path,**kw); r.raise_for_status(); return r.json()['data']
        def auth(email): return {'Authorization':'Bearer '+req('POST','auth/login',json={'email':email,'password':'StudyFlowDemo123!'})['token']}
        add('API HEALTH: '+str(req('GET','health')))
        home=c.get('http://127.0.0.1:8000/'); add(f'HTTP FRONTEND: {home.status_code}; manual browser test still required.')
        css_response=c.get('http://127.0.0.1:8000/assets/tailwind.css')
        css_matches=css_response.is_success and css_response.content==(root/'frontend/src/tailwind.css').read_bytes()
        add('SERVED TAILWIND CSS: '+('matches local file' if css_matches else 'FAIL / stale or unavailable; rebuild and restart runtime'))
        alice=auth('alice@example.test'); admin=auth('admin@example.test'); bob=auth('bob@example.test')
        courses=req('GET','courses',headers=alice); cid=courses[0]['id']; ids=[]
        def create(title,deadline):
            t=req('POST','tasks',headers=alice,json={'title':title,'description':'Synthetic verification only','courseId':cid,'deadline':deadline,'priority':'high','status':'open'}); ids.append(t['id']); return t['id']
        try:
            task=create('[VERIFY] CRUD test',(date.today()+timedelta(days=7)).isoformat()); obj=req('GET',f'tasks/{task}',headers=alice)
            denied=c.get(f'tasks/{task}',headers=bob).status_code
            changed=req('PUT',f'tasks/{task}',headers=alice,json={**{k:obj[k] for k in ('title','description','courseId','deadline','priority')},'status':'completed'})
            add(f"LIVE CRUD: created/read/updated task; status={changed['status']}; cross-owner HTTP {denied} (expected 404).")
            req('DELETE',f'tasks/{task}',headers=alice); ids.remove(task); add('LIVE CRUD: delete PASS.')
            if offline: add('TELEGRAM ALERT: SKIPPED (offline verification requested).')
            elif config.get('TELEGRAM_BOT_TOKEN') and config.get('TELEGRAM_CHAT_ID'):
                before=req('GET','monitoring',headers=admin)['metrics']['overdue_tasks']
                if before>=5: add('TELEGRAM ALERT: SKIPPED — existing overdue threshold already active; clear demo tasks and retry.')
                else:
                    stamp=time.time()
                    for i in range(5): create(f'[VERIFY] Overdue demo {i+1}',(date.today()-timedelta(days=1)).isoformat())
                    add('Created five synthetic overdue tasks through actual API; waiting for independent monitor.')
                    wait=max(35,min(150,int(config.get('MONITOR_INTERVAL_SECONDS') or 60)*2+15)); deadline=time.monotonic()+wait; found=None
                    while time.monotonic()<deadline:
                        alerts=req('GET','monitoring',headers=admin)['alerts']
                        found=next((a for a in alerts if a['metric']=='overdue_tasks' and a['createdAt']>=stamp and a['delivered']),None)
                        if found: break
                        time.sleep(3)
                    if found:
                        add('TELEGRAM ALERT: Telegram API accepted delivery; '+found['message'].replace('\n',' | '))
                        answer=input('Did you actually receive the message in Telegram? [y/N]: ').strip().lower()
                        add('HUMAN TELEGRAM RECEIPT: '+('confirmed by operator' if answer in ('y','yes','н','да') else 'NOT confirmed'))
                    else: add('TELEGRAM ALERT: NOT delivered/recorded in the verification window. Check monitor and Telegram settings.')
            else: add('TELEGRAM ALERT: SKIPPED (credentials missing).')
        finally:
            for tid in ids:
                try: req('DELETE',f'tasks/{tid}',headers=alice)
                except Exception: add(f'Cleanup failed for synthetic task ID {tid}; remove via UI.')
        add('Synthetic test tasks cleaned up (unless noted).')
except Exception as e: add('LIVE SYSTEM / ALERT CHECK: FAILED ('+type(e).__name__+'); confirm setup and demo seed.')
rc,out=run(['git','shortlog','-sn','--all'])
add('GIT SHORTLOG:\n'+(out.strip() if rc==0 and out.strip() else 'No actual team history available yet.'))
add('MANUAL BROWSER CHECK: '+('operator confirmed dashboard and CRUD' if input('Did you check dashboard and CRUD in browser? [y/N]: ').strip().lower() in ('y','yes','н','да') else 'not confirmed'))
add('END. Send this report and screenshots of dashboard/Telegram (hide credentials).')
