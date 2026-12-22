import time
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from redis.exceptions import RedisError
from app.api.dependencies import csrf, rate_limit, current_user, session_claims
from app.core.cache import cache
from app.core.config import settings
from app.core.db import get_db
from app.core.security import COOKIE, DUMMY_HASH, hash_password, verify_password, issue_token
from app.models import User, Workspace, Membership
from app.schemas.contracts import Register, Login
from app.services.audit import record

router = APIRouter(prefix="/auth", tags=["auth"])

def set_session(response: Response, user_id: str):
    response.set_cookie(COOKIE, issue_token(user_id), httponly=True, secure=settings().cookie_secure, samesite="strict", max_age=settings().access_minutes*60, path="/")
    response.headers["Cache-Control"] = "no-store"

@router.post("/register", status_code=201, dependencies=[Depends(csrf), Depends(rate_limit)])
def register(data: Register, response: Response, db: Session=Depends(get_db)):
    if not data.name.strip() or not data.workspace.strip():
        raise HTTPException(422, "Name and workspace cannot be blank")
    user = User(name=data.name.strip(), email=data.email.lower(), password_hash=hash_password(data.password))
    workspace = Workspace(name=data.workspace.strip())
    db.add_all([user, workspace])
    try:
        db.flush()
        db.add(Membership(user_id=user.id, workspace_id=workspace.id, role="owner"))
        record(db, workspace.id, user.id, "workspace.created")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Unable to register with this email")
    set_session(response, user.id)
    return {"id": user.id, "name": user.name, "email": user.email}

@router.post("/login", dependencies=[Depends(csrf), Depends(rate_limit)])
def login(data: Login, response: Response, db: Session=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    valid = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(401, "Invalid credentials")
    set_session(response, user.id)
    return {"id": user.id, "name": user.name, "email": user.email}

@router.get("/me")
def me(response: Response, user=Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return {"id": user.id, "name": user.name, "email": user.email}

@router.post("/logout", dependencies=[Depends(csrf)])
def logout(response: Response, claims=Depends(session_claims)):
    try:
        cache().setex("traceai:revoked:" + claims["jti"], max(1, int(claims["exp"]-time.time())+1), "1")
    except RedisError:
        raise HTTPException(503, "Session service unavailable")
    response.delete_cookie(COOKIE, path="/", secure=settings().cookie_secure, httponly=True, samesite="strict")
    return {"message": "Signed out"}
