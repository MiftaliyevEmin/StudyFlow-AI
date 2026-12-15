import os, secrets, hashlib, hmac, re
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import select
from .db import User, get_db

SECRET = os.getenv('JWT_SECRET') or secrets.token_hex(32)
if os.getenv('JWT_SECRET') and len(SECRET) < 32: raise RuntimeError('JWT_SECRET must be at least 32 characters')
ALGORITHM = 'HS256'
security = HTTPBearer(auto_error=False)

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600_000).hex()
    return f'{salt}${digest}'

def verify_password(password, stored):
    try:
        salt, digest = stored.split('$')
        return hmac.compare_digest(digest, hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600_000).hex())
    except (ValueError, TypeError): return False

def token_for(user):
    return jwt.encode({'sub':str(user.id),'exp':datetime.now(timezone.utc)+timedelta(hours=8),'iat':datetime.now(timezone.utc)}, SECRET, algorithm=ALGORITHM)

def current_user(auth: HTTPAuthorizationCredentials | None = Depends(security), db: Session = Depends(get_db)):
    if not auth: raise HTTPException(401, 'Missing or invalid bearer token')
    try:
        if os.getenv('ENABLE_HW2_MOCK_TOKENS') == '1' and auth.credentials in ('user-a-token','user-b-token','admin-token'):
            email = {'user-a-token':'alice@example.test','user-b-token':'bob@example.test','admin-token':'admin@example.test'}[auth.credentials]
            user = db.scalar(select(User).where(User.email==email))
        else:
            payload = jwt.decode(auth.credentials, SECRET, algorithms=[ALGORITHM], options={'require':['exp','sub']})
            user = db.get(User,int(payload['sub']))
    except (jwt.PyJWTError,ValueError,TypeError): user=None
    if not user: raise HTTPException(401,'Missing or invalid bearer token')
    return user

def admin_only(user=Depends(current_user)):
    if user.role!='admin': raise HTTPException(403,'Administrator access required')
    return user
