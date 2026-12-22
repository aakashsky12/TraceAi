"""Read-only source ingestion; no checkout or execution."""
import ast
import base64
import re
import time
from pathlib import PurePosixPath
import httpx
from app.log_engine.parser import redact

SUFFIXES={".py",".js",".jsx",".ts",".tsx",".java",".go",".rs",".cs",".rb",".sql",".kt",".php"}
IGNORED={"node_modules","vendor",".git","dist","build","venv",".venv","__pycache__","tests","test"}
MAX_FILES=30
MAX_CHARS=600_000

def acceptable(path):
    if not isinstance(path,str) or not path or len(path)>240 or "\\" in path or path.startswith("/") or "\x00" in path: return False
    p=PurePosixPath(path)
    return not any(seg in IGNORED or seg.startswith(".") or seg==".." for seg in p.parts) and p.suffix.lower() in SUFFIXES

def prepare_files(files):
    if not files or len(files)>MAX_FILES: raise ValueError("Provide 1 to 30 supported source files")
    result=[]; seen=set(); size=0
    for file in files:
        path=file["path"]; content=file["content"]
        if not acceptable(path) or path in seen: raise ValueError("Unsupported or duplicate source path")
        if len(content.encode())>100_000: raise ValueError("Each file must be at most 100 KB")
        size+=len(content.encode())
        if size>MAX_CHARS: raise ValueError("Source snapshot exceeds 600 KB")
        content=redact(content)
        symbols=[]
        if path.endswith(".py"):
            try:
                tree=ast.parse(content)
                symbols=[{"name":n.name,"line":n.lineno} for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))][:100]
            except (SyntaxError,ValueError,RecursionError):
                pass
        result.append({"path":redact(path),"content":content,"symbols":symbols})
        seen.add(path)
    return result

def import_github(repo):
    """Only public GitHub API, fixed hostname, no redirects, bounded per request."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}",repo) or any(p in (".","..") for p in repo.split("/")):
        raise ValueError("Use owner/repository")
    base="https://api.github.com/repos/"+repo
    deadline=time.monotonic()+40
    with httpx.Client(timeout=8,follow_redirects=False,headers={"Accept":"application/vnd.github+json","User-Agent":"TraceAI-MVP"}) as client:
        def get(url,limit=2_000_000):
            if time.monotonic()>deadline: raise ValueError("GitHub import timed out; try local source upload")
            with client.stream("GET",url) as r:
                r.raise_for_status()
                chunks=[]; size=0
                for chunk in r.iter_bytes():
                    size+=len(chunk)
                    if size>limit: raise ValueError("GitHub response exceeds import limit")
                    chunks.append(chunk)
            import json
            return json.loads(b"".join(chunks))
        commits=get(base+"/commits?per_page=1")
        if not isinstance(commits,list) or not commits: raise ValueError("Repository has no commits")
        head=commits[0]["sha"]; tree=commits[0]["commit"]["tree"]["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}",tree) or not re.fullmatch(r"[0-9a-f]{40}",head): raise ValueError("Invalid revision")
        listing=get(base+"/git/trees/"+tree+"?recursive=1")
        candidates=[x for x in listing.get("tree",[]) if x.get("type")=="blob" and x.get("mode") in ("100644","100755") and acceptable(x.get("path")) and 0<x.get("size",0)<=100_000 and re.fullmatch(r"[0-9a-f]{40}",x.get("sha",""))]
        # Prefer likely application source over ancillary code.
        candidates.sort(key=lambda x:(not any(s in x["path"].lower() for s in ("app/","src/","backend/","api/")),x["path"]))
        files=[]; total=0
        for item in candidates[:15]:
            if time.monotonic()>deadline: break
            if total+item["size"]>MAX_CHARS: continue
            blob=get(base+"/git/blobs/"+item["sha"],200_000)
            if blob.get("encoding")!="base64": continue
            try: content=base64.b64decode(blob["content"]).decode("utf-8")
            except (UnicodeError,ValueError,KeyError): continue
            total+=len(content.encode())
            files.append({"path":item["path"],"content":content})
        if not files: raise ValueError("No supported source files found")
        return head,prepare_files(files)
