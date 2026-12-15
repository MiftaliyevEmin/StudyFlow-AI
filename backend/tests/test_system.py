from datetime import date,timedelta
from sqlalchemy import select
from studyflow.db import Session,User,Alert,Metric,Task
from studyflow.ai import AIService
from studyflow.monitor import Monitor,snapshot,rules
import pytest

def signup(c,email='a@example.test'):
    r=c.post('/api/v1/auth/register',json={'name':'Test Student','email':email,'password':'password123'}); assert r.status_code==201,r.text
    return {'Authorization':'Bearer '+r.json()['data']['token']}
def course(c,h):
    r=c.post('/api/v1/courses',headers=h,json={'name':'Software Engineering'}); assert r.status_code==201,r.text; return r.json()['data']['id']
def payload(cid,**kw): return {'title':'Prepare slides','description':'Read the rubric','courseId':cid,'deadline':(date.today()+timedelta(days=2)).isoformat(),'priority':'high','status':'open',**kw}
def task(c,h,cid,**kw):
    r=c.post('/api/v1/tasks',headers=h,json=payload(cid,**kw)); assert r.status_code==201,r.text; return r.json()['data']['id']
def data(r): assert r.is_success,r.text; return r.json()['data']

def test_auth(client):
    h=signup(client); assert data(client.get('/api/v1/auth/me',headers=h))['role']=='student'
    assert client.get('/api/v1/tasks').status_code==401
    assert client.get('/api/v1/tasks',headers={'Authorization':'Bearer bad'}).status_code==401
    assert client.post('/api/v1/auth/login',json={'email':'a@example.test','password':'incorrect'}).status_code==401
    assert client.post('/api/v1/auth/login',json={'email':'a@example.test','password':'password123'}).status_code==200
    assert client.post('/api/v1/auth/register',json={'name':'Test','email':'a@example.test','password':'password123'}).status_code==409
    assert client.get('/api/v1/monitoring',headers=h).status_code==403

def test_crud_filters_dashboard(client):
    h=signup(client); cid=course(client,h); tid=task(client,h,cid)
    assert data(client.get(f'/api/v1/tasks/{tid}',headers=h))['title']=='Prepare slides'
    assert client.put(f'/api/v1/tasks/{tid}',headers=h,json=payload(cid,title='Revised slides',status='completed')).status_code==200
    assert data(client.get('/api/v1/dashboard',headers=h))['completed']==1
    assert len(data(client.get('/api/v1/tasks?status=completed',headers=h)))==1
    assert client.get('/api/v1/tasks?status=open',headers=h).json()['meta']['total']==0
    assert client.delete(f'/api/v1/tasks/{tid}',headers=h).status_code==200
    assert client.get(f'/api/v1/tasks/{tid}',headers=h).status_code==404

def test_ownership_and_admin(client):
    a=signup(client); b=signup(client,'b@example.test'); ca=course(client,a); cb=course(client,b); ta=task(client,a,ca); tb=task(client,b,cb)
    assert len(data(client.get('/api/v1/tasks',headers=a)))==1
    for method in ('GET','DELETE','PUT'):
        kw={'json':payload(cb)} if method=='PUT' else {}
        assert client.request(method,f'/api/v1/tasks/{tb}',headers=a,**kw).status_code==404
        kw={'json':payload(ca)} if method=='PUT' else {}
        assert client.request(method,f'/api/v1/tasks/{ta}',headers=b,**kw).status_code==404
    assert client.post('/api/v1/tasks',headers=a,json=payload(cb)).status_code==404
    with Session.begin() as db: db.scalar(select(User).where(User.email=='b@example.test')).role='admin'
    assert len(data(client.get('/api/v1/tasks',headers=b)))==2
    assert client.put(f'/api/v1/tasks/{ta}',headers=b,json=payload(ca,title='Admin revised')).status_code==200
    assert client.delete(f'/api/v1/tasks/{ta}',headers=b).status_code==200
    assert client.get('/api/v1/monitoring',headers=b).status_code==200

def test_validation(client):
    h=signup(client); cid=course(client,h)
    for change in [{'title':'x'},{'deadline':'invalid'},{'priority':'urgent'},{'courseId':'1'},{'extra':'bad'}]:
        r=client.post('/api/v1/tasks',headers=h,json=payload(cid,**change)); assert r.status_code==400,r.text; assert r.json()['error']['details']
    assert client.patch('/api/v1/tasks',headers=h).status_code==405
    assert client.get('/api/v1/tasks/999999',headers=h).status_code==404

def test_ai_fallback_save_and_discard(client):
    h=signup(client); cid=course(client,h); tid=task(client,h,cid)
    b=data(client.post(f'/api/v1/tasks/{tid}/breakdown',headers=h)); assert b['source']=='fallback' and b['warning'] and len(b['steps'])==4
    assert data(client.get('/api/v1/suggestions',headers=h))==[]
    assert data(client.put(f"/api/v1/suggestions/{b['id']}/save",headers=h))['saved']
    assert len(data(client.get('/api/v1/suggestions',headers=h)))==1
    p=data(client.post('/api/v1/study-plans',headers=h,json={'minutes':30})); assert sum(s['minutes'] for s in p['steps'])<=30
    assert client.delete(f"/api/v1/suggestions/{p['id']}",headers=h).status_code==200
    assert data(client.get(f'/api/v1/tasks/{tid}',headers=h))['status']=='open'
    other=signup(client,'other@example.test'); assert client.put(f"/api/v1/suggestions/{b['id']}/save",headers=other).status_code==404

@pytest.mark.parametrize('case,output,expected',[
 ('valid',{'steps':[{'taskId':1,'title':'Review notes','minutes':15}]},'gemini'),
 ('unknown task',{'steps':[{'taskId':99,'title':'Review notes','minutes':15}]},'fallback'),
 ('budget overflow',{'steps':[{'taskId':1,'title':'Review notes','minutes':90}]},'fallback'),
 ('invalid duration',{'steps':[{'taskId':1,'title':'Review notes','minutes':-1}]},'fallback'),
 ('missing field',{'steps':[{'taskId':1,'title':'Review notes'}]},'fallback'),
 ('wrong type',{'steps':[{'taskId':1,'title':'Review notes','minutes':'15'}]},'fallback'),
])
def test_ai_contract(client,monkeypatch,case,output,expected):
    service=AIService(); monkeypatch.setattr(service,'request',lambda prompt:output)
    result,source,warning=service.generate('plan',[{'id':1,'title':'Review notes','deadline':'2027-01-01','priority':'high'}],30)
    assert source==expected; assert bool(warning)==(expected=='fallback'); assert sum(s['minutes'] for s in result['steps'])<=30

def test_ai_transport_failure(client,monkeypatch):
    service=AIService()
    def fail(_): raise TimeoutError('test')
    monkeypatch.setattr(service,'request',fail)
    assert service.generate('breakdown',[{'id':1,'title':'Study'}])[1]=='fallback'

def test_monitor_live_threshold_and_dedup(client):
    h=signup(client); cid=course(client,h); tid=task(client,h,cid)
    for _ in range(3): client.post(f'/api/v1/tasks/{tid}/breakdown',headers=h)
    with Session() as db: s=snapshot(db)
    assert s['ai_failures_10m']==3
    messages=[]; m=Monitor(send=lambda message: messages.append(message) or True)
    for rule in rules(s): m.evaluate(*rule)
    for rule in rules(s): m.evaluate(*rule)
    assert len(messages)==1 and 'Value: 3' in messages[0] and 'Threshold:' in messages[0]
    with Session() as db: assert db.scalar(select(Alert)).delivered is True

def test_database_constraints(client):
    from sqlalchemy.exc import IntegrityError
    a=signup(client); b=signup(client,'b@example.test'); ca=course(client,a); cb=course(client,b)
    owner=data(client.get('/api/v1/auth/me',headers=a))['id']
    with pytest.raises(IntegrityError):
        with Session.begin() as db: db.add(Task(owner_id=owner,course_id=cb,title='Bad foreign key',deadline='2027-01-01',priority='medium',status='open'))

def test_greeting_health(client):
    r=client.get('/api/v1/greeting'); assert r.status_code==200 and 'text/html' in r.headers['content-type'] and 'Team REN' in r.text
    assert data(client.get('/api/v1/health'))['database']=='up'
