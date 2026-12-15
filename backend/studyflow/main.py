import json, logging, time, os
from contextlib import asynccontextmanager
from datetime import date
from fastapi import FastAPI, Depends, HTTPException, Request, Query
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import ROOT, User, Course, Task, Suggestion, Metric, Alert, Session as DBSession, get_db, init_db, record_metric
from .security import hash_password, verify_password, token_for, current_user, admin_only
from .schemas import Register, Credentials, CourseInput, TaskInput, PlanInput
from .ai import AIService

logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
log=logging.getLogger('studyflow')
@asynccontextmanager
async def lifespan(app):
    init_db(); yield
app=FastAPI(title='StudyFlow AI',version='1.0.0',lifespan=lifespan)

def ok(data=None,message='Request successful',meta=None):
    result={'success':True,'message':message,'data':data}
    if meta is not None: result['meta']=meta
    return result
CODES={400:'VALIDATION_ERROR',401:'UNAUTHORIZED',403:'FORBIDDEN',404:'NOT_FOUND',405:'METHOD_NOT_ALLOWED',409:'CONFLICT',500:'INTERNAL_ERROR',503:'SERVICE_UNAVAILABLE'}
@app.exception_handler(StarletteHTTPException)
async def http_error(request,exc):
    return JSONResponse({'success':False,'error':{'code':CODES.get(exc.status_code,'HTTP_ERROR'),'message':str(exc.detail)}},status_code=exc.status_code,headers=exc.headers)
@app.exception_handler(RequestValidationError)
async def validation_error(request,exc):
    details=[{'field':'.'.join(map(str,e['loc'][1:])) or 'body','message':e['msg']} for e in exc.errors()]
    return JSONResponse({'success':False,'error':{'code':'VALIDATION_ERROR','message':'The request contains invalid or missing fields.','details':details}},status_code=400)
@app.exception_handler(Exception)
async def unhandled(request,exc):
    log.error('Unexpected failure %s',type(exc).__name__)
    return JSONResponse({'success':False,'error':{'code':'INTERNAL_ERROR','message':'An unexpected server error occurred.'}},status_code=500)
@app.middleware('http')
async def metrics(request,call_next):
    start=time.perf_counter(); status=500
    try:
        response=await call_next(request); status=response.status_code; return response
    finally:
        if request.url.path.startswith('/api/v1/') and request.url.path not in ['/api/v1/health','/api/v1/monitoring']:
            try:
                with DBSession.begin() as db:
                    db.add(Metric(name='api_latency_ms',value=(time.perf_counter()-start)*1000))
                    db.add(Metric(name='server_errors',value=int(status>=500)))
            except Exception: log.warning('Could not record API metrics')

def user_view(u): return {'id':u.id,'name':u.name,'email':u.email,'role':u.role}
def task_view(t): return {'id':t.id,'ownerId':t.owner_id,'courseId':t.course_id,'title':t.title,'description':t.description,'deadline':t.deadline,'priority':t.priority,'status':t.status}
def course_view(c): return {'id':c.id,'name':c.name,'ownerId':c.owner_id}
def suggestion_view(s): return {'id':s.id,'taskId':s.task_id,'kind':s.kind,'source':s.source,'saved':s.saved,'steps':json.loads(s.payload)['steps']}
def commit(db):
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409,'The requested change conflicts with existing data')
def own_task(db,user,task_id):
    task=db.get(Task,task_id)
    if not task or (user.role!='admin' and task.owner_id!=user.id): raise HTTPException(404,'Task not found')
    return task

def own_course(db,owner_id,course_id):
    course=db.get(Course,course_id)
    if not course or course.owner_id!=owner_id: raise HTTPException(404,'Course not found')
    return course

@app.post('/api/v1/auth/register',status_code=201)
def register(data:Register,db:Session=Depends(get_db)):
    user=User(name=data.name,email=data.email.lower(),password_hash=hash_password(data.password),role='student')
    db.add(user); commit(db)
    return ok({'token':token_for(user),'user':user_view(user)},'Account created')
@app.post('/api/v1/auth/login')
def login(data:Credentials,db:Session=Depends(get_db)):
    user=db.scalar(select(User).where(User.email==data.email.lower()))
    if not user or not verify_password(data.password,user.password_hash): raise HTTPException(401,'Incorrect email or password')
    return ok({'token':token_for(user),'user':user_view(user)},'Signed in')
@app.get('/api/v1/auth/me')
def me(user=Depends(current_user)): return ok(user_view(user))

@app.get('/api/v1/courses')
def courses(user=Depends(current_user),db:Session=Depends(get_db)):
    q=select(Course).where(Course.owner_id==user.id).order_by(Course.name)
    return ok([course_view(c) for c in db.scalars(q)])
@app.post('/api/v1/courses',status_code=201)
def create_course(data:CourseInput,user=Depends(current_user),db:Session=Depends(get_db)):
    course=Course(name=data.name,owner_id=user.id); db.add(course); commit(db); return ok(course_view(course),'Course created')
@app.get('/api/v1/tasks')
def tasks(user=Depends(current_user),db:Session=Depends(get_db),courseId:int|None=None,status:str|None=None,deadlineBefore:date|None=None,page:int=Query(1,ge=1),perPage:int=Query(50,ge=1,le=100),mine:bool=False):
    q=select(Task)
    if user.role!='admin' or mine: q=q.where(Task.owner_id==user.id)
    if courseId is not None: q=q.where(Task.course_id==courseId)
    if status is not None:
        if status not in ('open','completed'): raise HTTPException(400,'Invalid task status')
        q=q.where(Task.status==status)
    if deadlineBefore: q=q.where(Task.deadline<=deadlineBefore.isoformat())
    total=db.scalar(select(func.count()).select_from(q.subquery()))
    rows=db.scalars(q.order_by(Task.deadline,Task.id).offset((page-1)*perPage).limit(perPage))
    return ok([task_view(t) for t in rows],meta={'total':total,'page':page,'perPage':perPage})
@app.get('/api/v1/tasks/{task_id}')
def get_task(task_id:int,user=Depends(current_user),db:Session=Depends(get_db)): return ok(task_view(own_task(db,user,task_id)))
@app.post('/api/v1/tasks',status_code=201)
def create_task(data:TaskInput,user=Depends(current_user),db:Session=Depends(get_db)):
    own_course(db,user.id,data.courseId)
    task=Task(owner_id=user.id,course_id=data.courseId,title=data.title,description=data.description,deadline=data.deadline.isoformat(),priority=data.priority,status=data.status)
    db.add(task); commit(db); return ok(task_view(task),'Task created successfully')
@app.put('/api/v1/tasks/{task_id}')
def update_task(task_id:int,data:TaskInput,user=Depends(current_user),db:Session=Depends(get_db)):
    task=own_task(db,user,task_id); own_course(db,task.owner_id,data.courseId)
    task.course_id=data.courseId; task.title=data.title; task.description=data.description; task.deadline=data.deadline.isoformat(); task.priority=data.priority; task.status=data.status
    commit(db); return ok(task_view(task),'Task updated')
@app.delete('/api/v1/tasks/{task_id}')
def delete_task(task_id:int,user=Depends(current_user),db:Session=Depends(get_db)):
    db.delete(own_task(db,user,task_id)); commit(db); return ok(None,'Task deleted')
@app.get('/api/v1/dashboard')
def dashboard(user=Depends(current_user),db:Session=Depends(get_db)):
    rows=list(db.scalars(select(Task).where(Task.owner_id==user.id).order_by(Task.deadline)))
    return ok({'total':len(rows),'completed':sum(t.status=='completed' for t in rows),'overdue':sum(t.status=='open' and t.deadline<date.today().isoformat() for t in rows),'upcoming':[task_view(t) for t in rows if t.status=='open'][:5]})

@app.post('/api/v1/tasks/{task_id}/breakdown',status_code=201)
def breakdown(task_id:int,user=Depends(current_user),db:Session=Depends(get_db)):
    task=own_task(db,user,task_id)
    if task.owner_id!=user.id: raise HTTPException(403,'AI suggestions can only be created for your own tasks')
    data=[{k:v for k,v in task_view(task).items() if k not in ('ownerId','courseId')}]
    # Release read transaction before calling external AI / separate metrics writer.
    db.rollback()
    result,source,warning=AIService().generate('breakdown',data)
    s=Suggestion(owner_id=user.id,task_id=task_id,kind='breakdown',source=source,payload=json.dumps(result)); db.add(s); commit(db)
    return ok({**suggestion_view(s),'warning':warning},'Suggestion generated')
@app.post('/api/v1/study-plans',status_code=201)
def plan(data:PlanInput,user=Depends(current_user),db:Session=Depends(get_db)):
    rows=[{k:v for k,v in task_view(t).items() if k not in ('ownerId','courseId')} for t in db.scalars(select(Task).where(Task.owner_id==user.id,Task.status=='open').order_by(Task.deadline).limit(50))]
    if not rows: raise HTTPException(400,'Add at least one unfinished assignment first')
    db.rollback(); result,source,warning=AIService().generate('plan',rows,data.minutes)
    s=Suggestion(owner_id=user.id,kind='plan',source=source,payload=json.dumps(result)); db.add(s); commit(db)
    return ok({**suggestion_view(s),'warning':warning},'Study plan generated')
@app.get('/api/v1/suggestions')
def suggestions(user=Depends(current_user),db:Session=Depends(get_db)):
    return ok([suggestion_view(s) for s in db.scalars(select(Suggestion).where(Suggestion.owner_id==user.id,Suggestion.saved==True).order_by(Suggestion.id.desc()))])
def own_suggestion(db,user,sid):
    s=db.get(Suggestion,sid)
    if not s or s.owner_id!=user.id: raise HTTPException(404,'Suggestion not found')
    return s
@app.put('/api/v1/suggestions/{sid}/save')
def save_suggestion(sid:int,user=Depends(current_user),db:Session=Depends(get_db)):
    s=own_suggestion(db,user,sid); s.saved=True; commit(db); return ok(suggestion_view(s),'Suggestion saved')
@app.delete('/api/v1/suggestions/{sid}')
def discard_suggestion(sid:int,user=Depends(current_user),db:Session=Depends(get_db)):
    db.delete(own_suggestion(db,user,sid)); commit(db); return ok(None,'Suggestion discarded')

@app.get('/api/v1/health')
def health(db:Session=Depends(get_db)):
    try: db.execute(text('SELECT 1')); return ok({'status':'up','database':'up'})
    except Exception: raise HTTPException(503,'Database unavailable')
@app.get('/api/v1/monitoring')
def monitoring(user=Depends(admin_only),db:Session=Depends(get_db)):
    from .monitor import snapshot
    alerts=list(db.scalars(select(Alert).order_by(Alert.id.desc()).limit(20)))
    return ok({'metrics':snapshot(db),'alerts':[{'metric':a.metric,'value':a.value,'threshold':a.threshold,'message':a.message,'delivered':a.delivered,'createdAt':a.created_at} for a in alerts]})

@app.get('/api/v1/greeting',response_class=HTMLResponse)
def greeting():
    from html import escape
    endpoints=''.join(f'<li><code>{escape(", ".join(sorted(r.methods)))} {escape(r.path)}</code> — {escape(r.name.replace("_"," "))}</li>' for r in app.routes if hasattr(r,'methods') and r.path.startswith('/api/v1/'))
    return HTMLResponse(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>StudyFlow API</title><style>body{{font:16px system-ui;background:#f1f5f9;color:#16263d;margin:0}}main{{max-width:780px;margin:40px auto;padding:24px;background:white;border-radius:20px}}li{{padding:6px;overflow-wrap:anywhere}}code{{color:#075985}}</style><main><h1>StudyFlow AI</h1><p>Student assignment manager and intelligent study planner.</p><p>API version 1 · Running</p><h2>Team REN</h2><ul><li>Muhammadrabboni Asoev — proposal: overview and features; student ID pending</li><li>Nariman Huseynov — proposal: stack and API design; student ID pending</li><li>Emin Miftaliyev — proposal: requirements and monitoring; student ID pending</li></ul><p>Implementation contributions must be confirmed by team.</p><h2>Endpoints</h2><ul>{endpoints}</ul><p><a href="/docs">Open Swagger</a> · <a href="/">Open application</a></p></main></html>''')

frontend=ROOT/'frontend'
app.mount('/assets',StaticFiles(directory=frontend/'src'),name='assets')
app.mount('/vendor',StaticFiles(directory=frontend/'vendor'),name='vendor')
@app.get('/',include_in_schema=False)
def home(): return FileResponse(frontend/'index.html')
