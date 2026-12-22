"""Exercise the actual frontend proxy and backend stack; creates a unique test workspace."""
import json
import os
import urllib.request
import urllib.error
import uuid
from http.cookiejar import CookieJar
BASE = os.getenv("TRACEAI_SMOKE_URL", "http://localhost:3000")
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
def request(path, body=None, expected=200):
    req = urllib.request.Request(BASE+"/api/v1"+path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type":"application/json","X-TraceAI-Request":"1"})
    try:
        with client.open(req,timeout=15) as r:
            status=r.status
            data=json.load(r)
    except urllib.error.HTTPError as e:
        status=e.code
        data=json.load(e)
    assert status==expected, (path,status,data)
    return data
assert request("/ready")["status"]=="ready"
email="smoke-"+uuid.uuid4().hex+"@example.com"
request("/auth/register",{"name":"Smoke Test","email":email,"password":uuid.uuid4().hex,"workspace":"Smoke test"},201)
assert request("/auth/me")["email"]==email
wid=request("/workspaces")[0]["id"]
project=request(f"/workspaces/{wid}/projects",{"name":"Smoke API"},201)
assert request(f"/workspaces/{wid}/projects")[0]["name"]=="Smoke API"
assert len(request(f"/workspaces/{wid}/audit"))==2
path=f"/workspaces/{wid}/projects/{project['id']}"
d=request(path+"/demo",{"scenario":"pool"},201)
r=request(path+"/investigations",{"batch_id":d["batch"]["id"],"snapshot_id":d["snapshot"]["id"]},201)
assert r["report"]["hypotheses"][0]["key"]=="database_pool"
assert r["report"]["anomalies"]["anomaly_count"]>=1
assert request(path+"/investigations/"+r["id"])["report"]==r["report"]
request("/auth/logout",{})
request("/auth/me",expected=401)
print("Full-stack HTTP smoke test passed.")
