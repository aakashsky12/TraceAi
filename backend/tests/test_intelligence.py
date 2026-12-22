import json
import pytest
import httpx
from app.log_engine.parser import parse_logs,redact
from app.ml_engine.anomalies import score_windows
from app.code_engine.source import prepare_files,import_github
from app.services.investigator import investigate,enrich_with_ollama
from app.evaluation.scenarios import demo,SCENARIOS
from app.api import intelligence

def setup(client,email="analyst@example.com"):
    assert client.post("/api/v1/auth/register",json={"name":"Analyst","email":email,"password":"secure-password-123","workspace":"Lab"}).status_code==201
    wid=client.get("/api/v1/workspaces").json()[0]["id"]
    pid=client.post(f"/api/v1/workspaces/{wid}/projects",json={"name":"Sample API"}).json()["id"]
    return f"/api/v1/workspaces/{wid}/projects/{pid}"

def test_text_log_and_mask():
    e=parse_logs("2026-12-21T10:00:00Z ERROR api_key=abc123 connection pool exhausted")[0]
    assert e["level"]=="ERROR" and e["timestamp"].startswith("2026-12-21")
    assert "abc123" not in json.dumps(e) and "[REDACTED]" in e["message"]

def test_json_log_mask():
    x=parse_logs('[{"level":"warning","message":"password=abcd","service":"db"}]')[0]
    assert x["level"]=="WARNING" and x["service"]=="db" and "abcd" not in x["message"]

def test_jsonl():
    e=parse_logs('{"level":"INFO","message":"ok"}\n{"level":"ERROR","message":"broken"}')
    assert [x["level"] for x in e]==["INFO","ERROR"]

def test_csv():
    e=parse_logs('timestamp,level,message\n2026-01-01T00:00:00Z,ERROR,"a, b"')
    assert e[0]["message"]=="a, b"

@pytest.mark.parametrize("raw,fmt",[("","auto"),("{bad}","jsonl"),("[]","json"),("1","json"),("[1]","json"),("a,b\nc,d","csv"),("x\n"*5001,"text"),("x"*1000001,"text")])
def test_invalid_logs(raw,fmt):
    with pytest.raises(ValueError):parse_logs(raw,fmt)

def test_multiple_secrets():
    x=redact("Authorization: Bearer abc.def token='verysecret' postgresql://a:password@db")
    assert all(s not in x for s in ["abc.def","verysecret",":password@"])
    assert x.count("[REDACTED]")>=3

def test_source_bounds_and_ast():
    f=prepare_files([{"path":"src/db.py","content":"def f():\n    return 1"}])
    assert f[0]["symbols"]==[{"name":"f","line":1}]
    for path in ("../db.py","/db.py",".env","node_modules/db.js","foo\\bar.py"):
        with pytest.raises(ValueError):prepare_files([{"path":path,"content":"x"}])

def test_source_secret_mask():
    assert "verysecret" not in prepare_files([{"path":"db.py","content":"password='verysecret'"}])[0]["content"]

@pytest.mark.parametrize("scenario",list(SCENARIOS))
def test_controlled_investigations(scenario):
    expected,rows,files=demo(scenario)
    report=investigate(parse_logs(json.dumps(rows),"json"),prepare_files(files))
    assert report["hypotheses"][0]["key"]==expected
    assert report["stats"]["errors"]==20
    assert report["anomalies"]["method"]=="isolation_forest"
    assert any(w["anomaly"] and w["start"]==181 for w in report["anomalies"]["windows"])
    assert report["code_evidence"]
    ids={e["id"] for e in report["log_evidence"]}
    assert all(set(h["evidence_ids"])<=ids for h in report["hypotheses"])

def test_small_window():
    result=score_windows(parse_logs("INFO ok\nERROR broken"))
    assert result["method"]=="insufficient_data" and result["anomaly_count"]==0

def test_clean_logs_no_root_cause():
    r=investigate(parse_logs("INFO request completed\nINFO request complete"))
    assert r["hypotheses"]==[] and r["stats"]["errors"]==0

def test_end_to_end_persistence(client):
    path=setup(client)
    d=client.post(path+"/demo",json={"scenario":"pool"})
    assert d.status_code==201;d=d.json()
    b=d["batch"]["id"];s=d["snapshot"]["id"]
    assert client.get(path+"/logs").json()[0]["event_count"]==240
    detail=client.get(path+"/logs/"+b+"?offset=180&limit=20").json()
    assert len(detail["events"])==20 and detail["events"][0]["level"]=="ERROR"
    r=client.post(path+"/investigations",json={"batch_id":b,"snapshot_id":s})
    assert r.status_code==201
    data=r.json()
    assert data["report"]["hypotheses"][0]["key"]=="database_pool"
    assert client.get(path+"/investigations/"+data["id"]).json()["report"]==data["report"]
    assert client.get(path+"/investigations").json()[0]["id"]==data["id"]

def test_uploads_and_validation(client):
    path=setup(client)
    r=client.post(path+"/logs",json={"name":"upload.log","content":"ERROR api_key=do-not-store","format":"text"})
    assert r.status_code==201
    assert "do-not-store" not in client.get(path+"/logs/"+r.json()["id"]).text
    s=client.post(path+"/sources",json={"label":"Local","files":[{"path":"db.py","content":"def open_db(): pass"}]})
    assert s.status_code==201
    assert client.post(path+"/sources",json={"label":"Bad","files":[{"path":"../db.py","content":"x"}]}).status_code==422
    assert client.post(path+"/logs",json={"name":"x","content":"not-a-json","format":"json"}).status_code==422
    invalid=client.post(path+"/logs",json={"name":"x","content":"SECRET-DO-NOT-ECHO","format":"bad"})
    assert invalid.status_code==422 and "SECRET-DO-NOT-ECHO" not in invalid.text

def test_tenant_scope_for_all_intelligence_routes(client):
    path=setup(client)
    d=client.post(path+"/demo",json={}).json()
    other=setup(client,"other@example.com")
    assert client.get(path+"/logs").status_code==404
    assert client.get(path+"/sources").status_code==404
    assert client.post(path+"/demo",json={}).status_code==404
    assert client.post(other+"/investigations",json={"batch_id":d["batch"]["id"],"snapshot_id":d["snapshot"]["id"]}).status_code==404

def test_project_scope_within_workspace(client):
    path=setup(client)
    d=client.post(path+"/demo",json={}).json()
    base=path.rsplit("/",1)[0]
    p=client.post(base,json={"name":"Another"}).json()["id"]
    other=base+"/"+p
    b=client.post(other+"/logs",json={"name":"test","content":"ERROR QueuePool limit"}).json()["id"]
    assert client.post(other+"/investigations",json={"batch_id":b,"snapshot_id":d["snapshot"]["id"]}).status_code==404
    assert client.get(other+"/logs/"+d["batch"]["id"]).status_code==404

def test_viewer_cannot_modify_investigation(client):
    path=setup(client)
    d=client.post(path+"/demo",json={}).json()
    wid=path.split("/")[4]
    setup(client,"viewer@example.com")
    client.post("/api/v1/auth/login",json={"email":"analyst@example.com","password":"secure-password-123"})
    assert client.post(f"/api/v1/workspaces/{wid}/members",json={"email":"viewer@example.com","role":"viewer"}).status_code==201
    client.post("/api/v1/auth/login",json={"email":"viewer@example.com","password":"secure-password-123"})
    assert client.get(path+"/logs").status_code==200
    assert client.post(path+"/demo",json={}).status_code==403
    assert client.post(path+"/investigations",json={"batch_id":d["batch"]["id"]}).status_code==403

def test_csrf_intelligence(client):
    path=setup(client)
    client.headers.pop("X-TraceAI-Request")
    assert client.post(path+"/demo",json={}).status_code==403

def test_github_import_endpoint_mocked(client,monkeypatch):
    path=setup(client)
    monkeypatch.setattr(intelligence,"import_github",lambda _:("a"*40,prepare_files([{"path":"src/app.py","content":"print('test')"}])))
    r=client.post(path+"/github",json={"repository":"owner/repo"})
    assert r.status_code==201 and r.json()["revision"]=="a"*40

@pytest.mark.parametrize("repo",["https://evil.example/a","../../x","owner/..","owner/a?test"])
def test_github_rejects_invalid_locator(repo):
    with pytest.raises(ValueError):import_github(repo)

def test_ollama_validated_citations(monkeypatch):
    from app.services import investigator
    class Config:
        ollama_url="http://127.0.0.1:11434"
        ollama_model="test-model"
    monkeypatch.setattr(investigator,"settings",lambda:Config())
    report=investigate(parse_logs("ERROR QueuePool limit"))
    monkeypatch.setattr(httpx,"post",lambda *a,**k:httpx.Response(200,json={"response":json.dumps({"summary":"Possible pool exhaustion","evidence_ids":["L0001"]})},request=httpx.Request("POST","http://localhost")))
    assert enrich_with_ollama(report)["llm"]["status"]=="generated"
    monkeypatch.setattr(httpx,"post",lambda *a,**k:httpx.Response(200,json={"response":json.dumps({"summary":"Made-up citation","evidence_ids":["L9999"]})},request=httpx.Request("POST","http://localhost")))
    assert enrich_with_ollama(report)["llm"]["status"]=="unavailable"

def test_ollama_unavailable_fallback(monkeypatch):
    from app.services import investigator
    class Config:
        ollama_model="test-model"
        ollama_url="http://127.0.0.1:11434"
    monkeypatch.setattr(investigator,"settings",lambda:Config())
    def broken(*a,**k):raise httpx.ConnectError("unavailable")
    monkeypatch.setattr(httpx,"post",broken)
    r=enrich_with_ollama(investigate(parse_logs("ERROR QueuePool limit")))
    assert r["llm"]["status"]=="unavailable" and r["hypotheses"][0]["key"]=="database_pool"


def test_full_batch_search_and_pagination(client):
    path=setup(client)
    rows=[{"level":"INFO","message":"normal","service":"api"} for _ in range(125)]
    rows += [{"level":"ERROR","message":"UPSTREAM Timeout","service":"billing"} for _ in range(3)]
    bid=client.post(path+"/logs",json={"name":"test","content":json.dumps(rows),"format":"json"}).json()["id"]
    url=path+"/logs/"+bid
    result=client.get(url,params={"q":"billing","level":"ERROR","offset":1,"limit":1}).json()
    assert result["matched_count"]==3 and result["events"][0]["id"]=="L0127"
    assert result["event_count"]==128 and result["stats"]["total"]==128
    assert client.get(url,params={"q":"timeout"}).json()["matched_count"]==3
    assert client.get(url,params={"q":"absent"}).json()["events"]==[]
    assert client.get(url,params={"level":"invalid"}).status_code==422
    assert client.get(url,params={"q":"x"*201}).status_code==422


def make_report(client,path,logs):
    bid=client.post(path+"/logs",json={"name":"test","content":logs}).json()["id"]
    return client.post(path+"/investigations",json={"batch_id":bid}).json()["id"]


def test_comparison_normalized_rates_and_signatures(client):
    path=setup(client)
    before=make_report(client,path,"ERROR QueuePool limit\nINFO ok")
    after=make_report(client,path,"ERROR ReadTimeout\nINFO ok\nINFO ok\nINFO ok")
    url=path+"/investigations/"+after+"/compare"
    res=client.get(url,params={"baseline_id":before})
    assert res.status_code==200
    data=res.json()
    assert data["before"]["error_rate"]==50 and data["after"]["error_rate"]==25
    assert data["delta"]["errors"]==0 and data["delta"]["error_rate"]==-25
    assert {s["key"]:s["status"] for s in data["signatures"]}=={"database_pool":"not_reported_in_current","upstream_timeout":"newly_reported"}
    assert client.get(url,params={"baseline_id":after}).status_code==422


def test_comparison_isolation(client):
    path=setup(client)
    old=make_report(client,path,"ERROR QueuePool limit")
    base=path.rsplit("/",1)[0]
    pid=client.post(base,json={"name":"Another"}).json()["id"]
    other=base+"/"+pid
    current=make_report(client,other,"INFO ok")
    assert client.get(other+"/investigations/"+current+"/compare",params={"baseline_id":old}).status_code==404
    new=setup(client,"other@example.com")
    assert client.get(path+"/investigations/"+old+"/compare",params={"baseline_id":old}).status_code==404


def test_comparison_viewer_read(client):
    path=setup(client)
    old=make_report(client,path,"ERROR QueuePool limit")
    new=make_report(client,path,"ERROR QueuePool limit\nINFO ok")
    wid=path.split("/")[4]
    setup(client,"reader@example.com")
    client.post("/api/v1/auth/login",json={"email":"analyst@example.com","password":"secure-password-123"})
    assert client.post(f"/api/v1/workspaces/{wid}/members",json={"email":"reader@example.com","role":"viewer"}).status_code==201
    client.post("/api/v1/auth/login",json={"email":"reader@example.com","password":"secure-password-123"})
    data=client.get(path+"/investigations/"+new+"/compare",params={"baseline_id":old}).json()
    assert data["signatures"][0]["status"]=="observed_in_both"
