import jwt
import pytest
from app.core.security import hash_password, verify_password, issue_token, decode_token
from app.core.config import settings

def register(client, email="alice@example.com", password="long-password-123"):
    return client.post("/api/v1/auth/register", json={"name":"Alice","email":email,"password":password,"workspace":"Team"})

def login(client, email="alice@example.com", password="long-password-123"):
    return client.post("/api/v1/auth/login", json={"email":email,"password":password})

def workspace(client):
    return client.get("/api/v1/workspaces").json()[0]["id"]

def projects(wid):
    return f"/api/v1/workspaces/{wid}/projects"

def members(wid):
    return f"/api/v1/workspaces/{wid}/members"

def test_health(client):
    assert client.get("/api/v1/health").json()["status"]=="ok"

def test_password_hash():
    h=hash_password("long-password-123")
    assert h.startswith("$argon2id$")
    assert verify_password("long-password-123",h)
    assert not verify_password("bad",h)

def test_jwt_validation():
    t=issue_token("abc")
    assert decode_token(t)["sub"]=="abc"
    bad=jwt.encode({"sub":"abc"}, settings().jwt_secret, algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(bad)

def test_register_owner_session(client):
    r=register(client)
    assert r.status_code==201
    assert "HttpOnly" in r.headers["set-cookie"] and "SameSite=strict" in r.headers["set-cookie"]
    assert client.get("/api/v1/auth/me").json()["email"]=="alice@example.com"
    assert client.get("/api/v1/workspaces").json()[0]["role"]=="owner"
    assert "password" not in r.text

def test_duplicate_registration(client):
    assert register(client).status_code==201
    assert register(client).status_code==409
    assert len(client.get("/api/v1/workspaces").json())==1

def test_password_validation(client):
    assert register(client,password="short").status_code==422

def test_bad_credentials(client):
    register(client)
    assert login(client,password="wrong").status_code==401
    assert login(client,email="unknown@example.com").status_code==401

def test_logout_revokes_token(client):
    register(client)
    cookie=client.cookies["traceai_session"]
    assert client.post("/api/v1/auth/logout",json={}).status_code==200
    assert client.get("/api/v1/auth/me").status_code==401
    client.cookies.set("traceai_session",cookie)
    assert client.get("/api/v1/auth/me").status_code==401

def test_csrf_header_required(client):
    client.headers.pop("X-TraceAI-Request")
    assert register(client).status_code==403

def test_cross_site_rejected(client):
    client.headers["Sec-Fetch-Site"]="cross-site"
    assert register(client).status_code==403

def test_unauthenticated_access(client):
    assert client.get("/api/v1/workspaces").status_code==401

def test_project_create_and_list(client):
    register(client); wid=workspace(client)
    r=client.post(projects(wid),json={"name":"Billing","environment":"staging"})
    assert r.status_code==201
    assert client.get(projects(wid)).json()[0]["name"]=="Billing"
    assert client.post(projects(wid),json={"name":"Billing"}).status_code==409
    assert client.post(projects(wid),json={"name":"  "}).status_code==422
    assert client.post(projects(wid),json={"name":"X","environment":"bad"}).status_code==422

def test_tenant_isolation(client):
    register(client); w1=workspace(client)
    client.post(projects(w1),json={"name":"Private"})
    register(client,"bob@example.com"); w2=workspace(client)
    assert w1!=w2
    assert client.get(projects(w1)).status_code==404
    assert client.post(projects(w1),json={"name":"Unauthorized"}).status_code==404
    assert client.get(f"/api/v1/workspaces/{w1}/audit").status_code==404
    assert client.get(projects(w2)).json()==[]

def test_viewer_cannot_write(client):
    register(client); wid=workspace(client)
    register(client,"bob@example.com")
    login(client)
    assert client.post(members(wid),json={"email":"bob@example.com","role":"viewer"}).status_code==201
    login(client,"bob@example.com")
    assert client.get(projects(wid)).status_code==200
    assert client.post(projects(wid),json={"name":"Denied"}).status_code==403
    assert client.get(members(wid)).status_code==403

def test_developer_can_create_not_manage(client):
    register(client); wid=workspace(client)
    register(client,"bob@example.com");login(client)
    assert client.post(members(wid),json={"email":"bob@example.com","role":"developer"}).status_code==201
    login(client,"bob@example.com")
    assert client.post(projects(wid),json={"name":"API"}).status_code==201
    assert client.get(members(wid)).status_code==403

def test_admin_cannot_grant_admin_or_owner(client):
    register(client); wid=workspace(client)
    register(client,"bob@example.com");register(client,"carol@example.com");login(client)
    assert client.post(members(wid),json={"email":"bob@example.com","role":"admin"}).status_code==201
    login(client,"bob@example.com")
    assert client.post(members(wid),json={"email":"carol@example.com","role":"admin"}).status_code==403
    assert client.post(members(wid),json={"email":"carol@example.com","role":"owner"}).status_code==422
    assert client.post(members(wid),json={"email":"carol@example.com","role":"viewer"}).status_code==201

def test_audit_events(client):
    register(client); wid=workspace(client)
    client.post(projects(wid),json={"name":"API"})
    actions={x["action"] for x in client.get(f"/api/v1/workspaces/{wid}/audit").json()}
    assert actions=={"workspace.created","project.created"}

def test_rate_limit(client):
    from app.api import dependencies
    cache=dependencies.cache()
    # Prepopulate counter to avoid expensive password operations.
    import hashlib
    cache.data["traceai:auth:"+hashlib.sha256(b"testclient").hexdigest()]=20
    assert login(client).status_code==429

def test_invalid_session(client):
    client.cookies.set("traceai_session","invalid")
    assert client.get("/api/v1/auth/me").status_code==401

def test_expired_token_rejected(client):
    from datetime import datetime, timedelta, timezone
    now=datetime.now(timezone.utc)
    expired=jwt.encode({"sub":"abc","iat":now-timedelta(minutes=5),"exp":now-timedelta(seconds=1),"jti":"expired","iss":"traceai","aud":"traceai-web"},settings().jwt_secret,algorithm="HS256")
    client.cookies.set("traceai_session",expired)
    assert client.get("/api/v1/auth/me").status_code==401

def test_redis_failure_fails_closed(client,monkeypatch):
    from app.api import dependencies
    from redis.exceptions import ConnectionError
    class Down:
        def eval(self,*args):
            raise ConnectionError("offline")
        def exists(self,*args):
            raise ConnectionError("offline")
    register(client)
    monkeypatch.setattr(dependencies,"cache",lambda:Down())
    assert client.get("/api/v1/auth/me").status_code==503
    assert login(client).status_code==503

def test_registration_cannot_grant_another_workspace_role(client):
    register(client); wid=workspace(client)
    r=client.post("/api/v1/auth/register",json={"name":"Bob","email":"b@example.com","password":"long-password-123","workspace":"Other","role":"admin","workspace_id":wid})
    assert r.status_code==201
    assert client.get(projects(wid)).status_code==404
