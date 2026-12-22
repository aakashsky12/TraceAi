"""Bounded, non-executing parsing and best-effort secret masking."""
import csv
import io
import json
import re
from datetime import datetime, timezone
from collections import Counter

MAX_EVENTS = 5000
LEVELS = {"DEBUG","INFO","WARN","WARNING","ERROR","CRITICAL","FATAL","TRACE"}
SECRET = re.compile(r'(?i)(["\']?(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|token|authorization|client[_-]?secret)["\']?\s*[:=]\s*)(?:"[^"\n]*"|\'[^\'\n]*\'|(?:bearer\s+)?[^\s,;\}\]]+)')
BEARER = re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+')
URL_AUTH = re.compile(r'(://[^\s:/@]+:)[^\s/@]+(@)')
KEY = re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9_]{15,}|sk-[A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16}|eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)\b')
ISO = re.compile(r'\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?')
LEVEL = re.compile(r'\b(DEBUG|INFO|WARN(?:ING)?|ERROR|CRITICAL|FATAL|TRACE)\b',re.I)
PEM = re.compile(r'-----BEGIN [^-\n]*PRIVATE KEY-----[\s\S]*?-----END [^-\n]*PRIVATE KEY-----')

def redact(text: str) -> str:
    text = PEM.sub("[REDACTED PRIVATE KEY]", text)
    text = SECRET.sub(r'\1[REDACTED]', text)
    text = BEARER.sub("Bearer [REDACTED]", text)
    text = URL_AUTH.sub(r'\1[REDACTED]\2', text)
    return KEY.sub("[REDACTED]", text)

def timestamp(value):
    if not isinstance(value,str):
        return None
    try:
        d = datetime.fromisoformat(value.replace(",",".").replace("Z","+00:00"))
        return d.replace(tzinfo=timezone.utc).isoformat() if d.tzinfo is None else d.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None

def template(message):
    text = ISO.sub("<time>",message.lower())
    text = re.sub(r'\b[0-9a-f]{8}-[0-9a-f-]{27,}\b',"<uuid>",text)
    text = re.sub(r'\b\d+(?:\.\d+)?\b',"<num>",text)
    return re.sub(r'\s+'," ",text).strip()[:240]

def parse_logs(raw: str, fmt: str = "auto") -> list[dict]:
    if not raw.strip():
        raise ValueError("Log input is empty")
    if len(raw.encode()) > 1_000_000:
        raise ValueError("Log input exceeds 1 MB")
    # Mask multiline private-key blocks before splitting.
    raw = PEM.sub("[REDACTED PRIVATE KEY]",raw)
    if fmt == "auto":
        first = raw.strip().splitlines()[0].lower()
        fmt = "json" if raw.lstrip().startswith("[") else "jsonl" if raw.lstrip().startswith("{") else "csv" if "," in first and ("message" in first or "msg" in first) else "text"
    try:
        if fmt == "json":
            rows = json.loads(raw)
            if not isinstance(rows,list): raise ValueError("JSON logs must be an array")
        elif fmt == "csv":
            rows = list(csv.DictReader(io.StringIO(raw)))
            if not rows or not ({"message","msg"} & set(rows[0])):
                raise ValueError("CSV requires message or msg column")
        elif fmt == "jsonl":
            rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
            if len(rows)==1 and isinstance(rows[0],list): rows=rows[0]
        else:
            rows = [line for line in raw.splitlines() if line.strip()]
    except (json.JSONDecodeError,csv.Error):
        raise ValueError("Malformed log file for selected format") from None
    if not rows or len(rows)>MAX_EVENTS: raise ValueError("Provide 1 to 5,000 log records")
    events = []
    for i,row in enumerate(rows,1):
        if isinstance(row,dict):
            ts = timestamp(row.get("timestamp") or row.get("time") or row.get("ts"))
            level = str(row.get("level") or row.get("severity") or "UNKNOWN").upper()
            message = str(row.get("message") or row.get("msg") or row.get("error") or json.dumps(row,ensure_ascii=False))
            service = redact(str(row.get("service") or row.get("logger") or "application"))[:80]
        elif isinstance(row,str) and fmt=="text":
            match=ISO.search(row)
            ts=timestamp(match.group()) if match else None
            match=LEVEL.search(row)
            level=match.group().upper() if match else "UNKNOWN"
            message=row[match.end():].strip(" :-[]") if match else row
            service="application"
        else:
            raise ValueError("Structured records must be JSON objects")
        level={"WARN":"WARNING","FATAL":"CRITICAL"}.get(level,level)
        message=redact(message)[:3000]
        events.append({"id":f"L{i:04d}","timestamp":ts,"level":level if level in LEVELS else "UNKNOWN","service":service,"message":message,"template":template(message)})
    return events

def summarize(events):
    groups=Counter(e["template"] for e in events if e["level"] in {"ERROR","CRITICAL","WARNING"})
    return {"total":len(events),"errors":sum(e["level"] in {"ERROR","CRITICAL"} for e in events),"warnings":sum(e["level"]=="WARNING" for e in events),"levels":dict(Counter(e["level"] for e in events)),"groups":[{"template":t,"count":n} for t,n in groups.most_common(15)]}
