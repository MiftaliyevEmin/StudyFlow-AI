"""Explicit local demo data; never run against a production database."""
from datetime import date,timedelta
from sqlalchemy import select
from .db import init_db,Session,User,Course,Task
from .security import hash_password

def seed():
    init_db()
    with Session.begin() as db:
        for name,email,role in [('Alice','alice@example.test','student'),('Bob','bob@example.test','student'),('Demo Admin','admin@example.test','admin')]:
            if db.scalar(select(User).where(User.email==email)): continue
            u=User(name=name,email=email,password_hash=hash_password('StudyFlowDemo123!'),role=role); db.add(u); db.flush()
            if role=='admin': continue
            c=Course(name='Software Engineering',owner_id=u.id); db.add(c); db.flush()
            for title,days,priority in [('Prepare design presentation',3,'high'),('Review REST API notes',7,'medium')]:
                db.add(Task(owner_id=u.id,course_id=c.id,title=title,description='Read the course requirements and prepare deliverables.',deadline=(date.today()+timedelta(days=days)).isoformat(),priority=priority,status='open'))
    print('Demo accounts ready: alice@example.test, bob@example.test, admin@example.test / StudyFlowDemo123! (local only)')
if __name__=='__main__': seed()
