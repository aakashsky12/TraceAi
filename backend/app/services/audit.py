from app.models import AuditEvent

def record(db, workspace_id: str, user_id: str, action: str, detail: str = ""):
    db.add(AuditEvent(workspace_id=workspace_id, actor_id=user_id, action=action, detail=detail))
