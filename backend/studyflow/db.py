import os
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import create_engine, ForeignKey, String, Text, Integer, Float, Boolean, CheckConstraint, UniqueConstraint, Index, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')
DATABASE_URL = os.getenv('DATABASE_URL', f'sqlite:///{ROOT / "studyflow.db"}')
engine = create_engine(DATABASE_URL, pool_pre_ping=True, **({'connect_args': {'check_same_thread': False, 'timeout': 15}} if DATABASE_URL.startswith('sqlite') else {}))
if DATABASE_URL.startswith('sqlite'):
    @event.listens_for(engine, 'connect')
    def sqlite_fk(connection, _):
        cursor = connection.cursor(); cursor.execute('PRAGMA foreign_keys=ON'); cursor.execute('PRAGMA busy_timeout=15000'); cursor.close()
Session = sessionmaker(bind=engine, expire_on_commit=False)
class Base(DeclarativeBase): pass

def now(): return datetime.now(timezone.utc).timestamp()

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(12), default='student')
    __table_args__ = (CheckConstraint("role IN ('student','admin')"),)

class Course(Base):
    __tablename__ = 'courses'
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    name: Mapped[str] = mapped_column(String(100))
    __table_args__ = (UniqueConstraint('owner_id','name'), UniqueConstraint('id','owner_id'))

class Task(Base):
    __tablename__ = 'tasks'
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    course_id: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text, default='')
    deadline: Mapped[str] = mapped_column(String(10))
    priority: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default='open')
    created_at: Mapped[float] = mapped_column(Float, default=now)
    __table_args__ = (CheckConstraint("priority IN ('low','medium','high')"), CheckConstraint("status IN ('open','completed')"), Index('ix_task_owner_deadline','owner_id','deadline'))

# A composite FK prevents associating a task with someone else's course, even in SQL.
from sqlalchemy import ForeignKeyConstraint
Task.__table__.append_constraint(ForeignKeyConstraint(['course_id','owner_id'], ['courses.id','courses.owner_id'], ondelete='RESTRICT'))

class Suggestion(Base):
    __tablename__ = 'suggestions'
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey('tasks.id', ondelete='CASCADE'), nullable=True)
    kind: Mapped[str] = mapped_column(String(12))
    source: Mapped[str] = mapped_column(String(12))
    payload: Mapped[str] = mapped_column(Text)
    saved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[float] = mapped_column(Float, default=now)
    __table_args__ = (CheckConstraint("kind IN ('breakdown','plan')"), CheckConstraint("source IN ('gemini','fallback')"))

class Metric(Base):
    __tablename__ = 'metrics'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    value: Mapped[float] = mapped_column(Float)
    created_at: Mapped[float] = mapped_column(Float, default=now)
    __table_args__ = (Index('ix_metric_name_time','name','created_at'),)

class Alert(Base):
    __tablename__ = 'alerts'
    id: Mapped[int] = mapped_column(primary_key=True)
    metric: Mapped[str] = mapped_column(String(60))
    value: Mapped[float] = mapped_column(Float)
    threshold: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[float] = mapped_column(Float, default=now)

def init_db(): Base.metadata.create_all(engine)
def get_db():
    with Session() as db: yield db

def record_metric(name, value):
    with Session.begin() as db: db.add(Metric(name=name, value=value))
