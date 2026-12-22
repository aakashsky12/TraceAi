import json
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.api.dependencies import csrf, require_roles
from app.core.db import get_db
from app.models import Project, LogBatch, SourceSnapshot, Investigation
from app.schemas.intelligence import LogUpload,SourceUpload,GitHubImport,Investigate,DemoInput
from app.log_engine.parser import parse_logs,redact,summarize
from app.code_engine.source import prepare_files,import_github
from app.services.investigator import investigate,enrich_with_ollama
from app.services.comparison import compare_reports
from app.services.audit import record
from app.evaluation.scenarios import demo

router=APIRouter(prefix="/workspaces/{workspace_id}/projects/{project_id}",tags=["intelligence"])
read=Depends(require_roles())
write=Depends(require_roles("owner","admin","developer"))

def project(db,workspace_id,project_id):
    item=db.scalar(select(Project).where(Project.id==project_id,Project.workspace_id==workspace_id))
    if not item: raise HTTPException(404,"Project not found")
    return item

def owned(db,model,project_id,item_id):
    item=db.scalar(select(model).where(model.id==item_id,model.project_id==project_id))
    if not item: raise HTTPException(404,"Resource not found")
    return item

def quota(db,model,pid,limit=40):
    if db.scalar(select(func.count()).select_from(model).where(model.project_id==pid))>=limit:
        raise HTTPException(409,"Local MVP resource limit reached for this project")

def batch_meta(b):
    return {"id":b.id,"name":b.name,"event_count":b.event_count,"created_at":b.created_at}
def snapshot_meta(s):
    return {"id":s.id,"label":s.label,"revision":s.revision,"file_count":len(s.files),"paths":[f["path"] for f in s.files],"created_at":s.created_at}
def report_meta(r):
    return {"id":r.id,"batch_id":r.batch_id,"snapshot_id":r.snapshot_id,"summary":r.report["summary"],"created_at":r.created_at}
def store_batch(db,pid,name,events):
    quota(db,LogBatch,pid)
    b=LogBatch(project_id=pid,name=redact(name),event_count=len(events),events=events)
    db.add(b);db.flush();return b
def store_snapshot(db,pid,label,files,revision=""):
    quota(db,SourceSnapshot,pid)
    s=SourceSnapshot(project_id=pid,label=redact(label),revision=revision,files=files)
    db.add(s);db.flush();return s

@router.get("/logs")
def batches(workspace_id:str,project_id:str,member=read,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id)
    return [batch_meta(b) for b in db.scalars(select(LogBatch).where(LogBatch.project_id==project_id).order_by(LogBatch.created_at.desc()).limit(40))]

@router.get("/logs/{batch_id}")
def logs(workspace_id:str,project_id:str,batch_id:str,offset:int=0,limit:int=100,level:str=Query(default="",max_length=12),q:str=Query(default="",max_length=200),member=read,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id);b=owned(db,LogBatch,project_id,batch_id)
    if offset<0 or not 1<=limit<=200: raise HTTPException(422,"Invalid pagination")
    if level and level not in {"TRACE","DEBUG","INFO","WARNING","ERROR","CRITICAL","UNKNOWN"}:
        raise HTTPException(422,"Invalid log level")
    needle=q.strip().casefold()
    filtered=[e for e in b.events if (not level or e["level"]==level) and
              (not needle or any(needle in str(e.get(k,"")).casefold() for k in ("id","message","service","timestamp")))]
    return dict(batch_meta(b),stats=summarize(b.events),matched_count=len(filtered),events=filtered[offset:offset+limit])

@router.post("/logs",status_code=201,dependencies=[Depends(csrf)])
def upload(workspace_id:str,project_id:str,data:LogUpload,member=write,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id)
    try: events=parse_logs(data.content,data.format)
    except ValueError as e: raise HTTPException(422,str(e))
    b=store_batch(db,project_id,data.name,events)
    record(db,workspace_id,member.user_id,"logs.uploaded",b.id);db.commit()
    return batch_meta(b)

@router.get("/sources")
def sources(workspace_id:str,project_id:str,member=read,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id)
    return [snapshot_meta(s) for s in db.scalars(select(SourceSnapshot).where(SourceSnapshot.project_id==project_id).order_by(SourceSnapshot.created_at.desc()).limit(40))]

@router.post("/sources",status_code=201,dependencies=[Depends(csrf)])
def source_upload(workspace_id:str,project_id:str,data:SourceUpload,member=write,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id)
    try: files=prepare_files([f.model_dump() for f in data.files])
    except ValueError as e: raise HTTPException(422,str(e))
    s=store_snapshot(db,project_id,data.label,files)
    record(db,workspace_id,member.user_id,"source.uploaded",s.id);db.commit()
    return snapshot_meta(s)

@router.post("/github",status_code=201,dependencies=[Depends(csrf)])
def github(workspace_id:str,project_id:str,data:GitHubImport,member=write,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id);quota(db,SourceSnapshot,project_id)
    try: revision,files=import_github(data.repository)
    except ValueError as e: raise HTTPException(422,str(e))
    except (httpx.HTTPError,KeyError,TypeError): raise HTTPException(502,"GitHub import unavailable; try uploading source files")
    s=store_snapshot(db,project_id,data.repository,files,revision)
    record(db,workspace_id,member.user_id,"source.github",s.id);db.commit()
    return snapshot_meta(s)

@router.post("/demo",status_code=201,dependencies=[Depends(csrf)])
def make_demo(workspace_id:str,project_id:str,data:DemoInput,member=write,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id)
    _,rows,files=demo(data.scenario)
    b=store_batch(db,project_id,"Synthetic demo: "+data.scenario,parse_logs(json.dumps(rows),"json"))
    s=store_snapshot(db,project_id,"Synthetic demo: "+data.scenario,prepare_files(files))
    record(db,workspace_id,member.user_id,"demo.loaded",b.id);db.commit()
    return {"batch":batch_meta(b),"snapshot":snapshot_meta(s)}

@router.get("/investigations")
def history(workspace_id:str,project_id:str,member=read,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id)
    return [report_meta(r) for r in db.scalars(select(Investigation).where(Investigation.project_id==project_id).order_by(Investigation.created_at.desc()).limit(40))]

@router.post("/investigations",status_code=201,dependencies=[Depends(csrf)])
def run(workspace_id:str,project_id:str,data:Investigate,member=write,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id);quota(db,Investigation,project_id)
    b=owned(db,LogBatch,project_id,data.batch_id)
    s=owned(db,SourceSnapshot,project_id,data.snapshot_id) if data.snapshot_id else None
    report=investigate(b.events,s.files if s else [])
    if data.use_llm: report=enrich_with_ollama(report)
    r=Investigation(project_id=project_id,batch_id=b.id,snapshot_id=s.id if s else None,report=report)
    db.add(r);db.flush()
    record(db,workspace_id,member.user_id,"investigation.completed",r.id);db.commit()
    return dict(report_meta(r),report=report)

@router.get("/investigations/{report_id}")
def detail(workspace_id:str,project_id:str,report_id:str,member=read,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id);r=owned(db,Investigation,project_id,report_id)
    return dict(report_meta(r),report=r.report)


@router.get("/investigations/{report_id}/compare")
def compare(workspace_id:str,project_id:str,report_id:str,baseline_id:str=Query(min_length=36,max_length=36),member=read,db:Session=Depends(get_db)):
    project(db,workspace_id,project_id)
    current=owned(db,Investigation,project_id,report_id)
    baseline=owned(db,Investigation,project_id,baseline_id)
    if current.id==baseline.id:
        raise HTTPException(422,"Choose two different investigations")
    return compare_reports(report_meta(baseline),baseline.report,report_meta(current),current.report)
