"""Run only after configuring Gemini. Uses synthetic assignments, not student data."""
import json, time, statistics, os
from studyflow.ai import AIService
from studyflow.db import init_db

if not os.getenv('GEMINI_API_KEY'):
    raise SystemExit('Set GEMINI_API_KEY in .env first; no live result recorded.')
init_db(); ai=AIService(); rows=[]
tasks=[{'id':1,'title':'Prepare UML class diagram','description':'Identify classes, associations, and public methods.','deadline':'2027-01-10','priority':'high'}, {'id':2,'title':'Review database normalization','description':'Practice 1NF, 2NF and 3NF.','deadline':'2027-01-15','priority':'medium'}]
for kind,inputs,minutes in [('breakdown',[tasks[0]],None),('breakdown',[tasks[1]],None),('plan',tasks,30),('plan',tasks,90),('plan',tasks,15)]:
    start=time.perf_counter(); result,source,warning=ai.generate(kind,inputs,minutes)
    rows.append({'kind':kind,'minutes_budget':minutes,'source':source,'latency_ms':round((time.perf_counter()-start)*1000),'steps':result['steps'],'warning':warning})
valid=sum(x['source']=='gemini' for x in rows)
report={'cases':len(rows),'valid_live_gemini_outputs':valid,'live_valid_output_rate':valid/len(rows),'mean_latency_ms':round(statistics.mean(x['latency_ms'] for x in rows)),'results':rows,'limitation':'Measures acceptance of schema/task IDs/time budget, not educational quality.'}
print(json.dumps(report,indent=2,ensure_ascii=False))
