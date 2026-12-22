import hashlib
import jwt
from redis.exceptions import RedisError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.cache import cache
from app.core.db import get_db
from app.core.security import COOKIE, decode_token
from app.models import User, Membership

def csrf(request: Request):
    # A cross-site HTML form cannot send this custom header. No CORS is enabled.
    if request.headers.get("X-TraceAI-Request") != "1" or request.headers.get("Sec-Fetch-Site") == "cross-site":
        raise HTTPException(403, "Request origin not allowed")

def rate_limit(request: Request):
    # Do not trust client-provided forwarding headers.
    ip = request.client.host if request.client else "unknown"
    key = "traceai:auth:" + hashlib.sha256(ip.encode()).hexdigest()
    try:
        count = cache().eval("local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n", 1, key, 60)
    except RedisError:
        raise HTTPException(503, "Authentication temporarily unavailable")
    if count > 20:
        raise HTTPException(429, "Too many authentication attempts")

def session_claims(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Authentication required")
    try:
        claims = decode_token(token)
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired session")
    try:
        if cache().exists("traceai:revoked:" + claims["jti"]):
            raise HTTPException(401, "Session revoked")
    except RedisError:
        raise HTTPException(503, "Session service unavailable")
    return claims

def current_user(claims=Depends(session_claims), db: Session = Depends(get_db)):
    user = db.get(User, claims["sub"])
    if not user:
        raise HTTPException(401, "Authentication required")
    return user

def require_roles(*roles):
    def check(workspace_id: str, user=Depends(current_user), db: Session=Depends(get_db)):
        member = db.scalar(select(Membership).where(Membership.workspace_id == workspace_id, Membership.user_id == user.id))
        if member is None:
            raise HTTPException(404, "Workspace not found")
        if roles and member.role not in roles:
            raise HTTPException(403, "Insufficient permission")
        return member
    return check
