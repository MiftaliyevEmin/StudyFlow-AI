import os,tempfile
from pathlib import Path
# Test database is always isolated; no real API credentials or mock tokens.
_tmp=tempfile.TemporaryDirectory(prefix='studyflow-tests-')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(_tmp.name)/'test.db')
os.environ['JWT_SECRET']='isolated-test-secret-not-for-production-123456'
os.environ['GEMINI_API_KEY']=''
os.environ['TELEGRAM_BOT_TOKEN']=''
os.environ['TELEGRAM_CHAT_ID']=''
os.environ['ENABLE_HW2_MOCK_TOKENS']='0'
import pytest
from fastapi.testclient import TestClient
from studyflow.db import Base,engine,init_db
from studyflow.main import app
@pytest.fixture
def client():
    Base.metadata.drop_all(engine); init_db()
    with TestClient(app,raise_server_exceptions=False) as c: yield c

# On Windows, SQLite cannot unlink a database while pooled connections are open.
# This hook runs after fixture teardown, before TemporaryDirectory's finalizer.
def pytest_sessionfinish(session, exitstatus):
    from sqlalchemy.orm import close_all_sessions
    try:
        close_all_sessions()
        engine.dispose()
        _tmp.cleanup()
    except OSError as exc:
        print(f'Test database cleanup FAILED: {type(exc).__name__}: {exc}')
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
