from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.dependencies import current_user, require_roles, csrf
from app.core.db import get_db
from app.models import Workspace, Membership, User, Project, AuditEvent
from app.schemas.contracts import ProjectCreate, ProjectOut, MemberAdd
from app.services.audit import record

router = APIRouter(prefix="/workspaces", tags=["workspaces"])

@router.get("")
def list_workspaces(user=Depends(current_user), db: Session=Depends(get_db)):
    rows = db.execute(select(Workspace, Membership.role).join(Membership, Membership.workspace_id == Workspace.id).where(Membership.user_id == user.id)).all()
    return [{"id": w.id, "name": w.name, "role": role} for w, role in rows]

@router.get("/{workspace_id}/projects", response_model=list[ProjectOut])
def projects(workspace_id: str, member=Depends(require_roles()), db: Session=Depends(get_db)):
    return db.scalars(select(Project).where(Project.workspace_id == workspace_id).order_by(Project.created_at.desc())).all()

@router.post("/{workspace_id}/projects", response_model=ProjectOut, status_code=201, dependencies=[Depends(csrf)])
def create_project(workspace_id: str, data: ProjectCreate, member=Depends(require_roles("owner","admin","developer")), db: Session=Depends(get_db)):
    if not data.name.strip():
        raise HTTPException(422, "Project name cannot be blank")
    project = Project(workspace_id=workspace_id, name=data.name.strip(), description=data.description, environment=data.environment)
    db.add(project)
    try:
        db.flush()
        record(db, workspace_id, member.user_id, "project.created", project.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Project already exists")
    return project

@router.get("/{workspace_id}/members")
def members(workspace_id: str, member=Depends(require_roles("owner","admin")), db: Session=Depends(get_db)):
    rows = db.execute(select(User, Membership.role).join(Membership, Membership.user_id == User.id).where(Membership.workspace_id == workspace_id)).all()
    return [{"id": u.id, "name": u.name, "email": u.email, "role": r} for u,r in rows]

@router.post("/{workspace_id}/members", status_code=201, dependencies=[Depends(csrf)])
def add_member(workspace_id: str, data: MemberAdd, member=Depends(require_roles("owner","admin")), db: Session=Depends(get_db)):
    if data.role == "admin" and member.role != "owner":
        raise HTTPException(403, "Only owners can add admins")
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user:
        raise HTTPException(404, "Register this user first")
    db.add(Membership(workspace_id=workspace_id, user_id=user.id, role=data.role))
    record(db, workspace_id, member.user_id, "member.added", user.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "User is already a member")
    return {"id": user.id, "role": data.role}

@router.get("/{workspace_id}/audit")
def audit(workspace_id: str, member=Depends(require_roles("owner","admin")), db: Session=Depends(get_db)):
    events = db.scalars(select(AuditEvent).where(AuditEvent.workspace_id == workspace_id).order_by(AuditEvent.created_at.desc()).limit(100)).all()
    return [{"id": e.id, "action": e.action, "detail": e.detail, "actor_id": e.actor_id, "created_at": e.created_at} for e in events]
