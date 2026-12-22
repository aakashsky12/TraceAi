"""Run with python -m app.evaluation.benchmark from backend/. Synthetic fixtures only."""
import json
from app.evaluation.scenarios import SCENARIOS,demo
from app.log_engine.parser import parse_logs
from app.code_engine.source import prepare_files
from app.services.investigator import investigate
from sklearn.metrics import precision_recall_fscore_support

def benchmark():
    results=[];y=[];pred=[]
    for scenario in SCENARIOS:
        expected,rows,files=demo(scenario)
        r=investigate(parse_logs(json.dumps(rows),"json"),prepare_files(files))
        keys=[h["key"] for h in r["hypotheses"]]
        matches=[c["path"] for c in r["code_evidence"]]
        for w in r["anomalies"]["windows"]:
            y.append(int(w["start"]==181));pred.append(int(w["anomaly"]))
        results.append({"scenario":scenario,"expected":expected,"top1":keys[0] if keys else None,"top3_correct":expected in keys[:3],"source_hit":files[0]["path"] in matches,"anomaly_count":r["anomalies"]["anomaly_count"]})
    precision,recall,f1,_=precision_recall_fscore_support(y,pred,average="binary",zero_division=0)
    n=len(results)
    return {"dataset":"six synthetic controlled failures; templates intentionally align with the diagnostic rules; not held-out or production performance","scenarios":results,"top1_accuracy":sum(r["top1"]==r["expected"] for r in results)/n,"top3_accuracy":sum(r["top3_correct"] for r in results)/n,"source_hit_rate":sum(r["source_hit"] for r in results)/n,"window_precision":float(precision),"window_recall":float(recall),"window_f1":float(f1)}
if __name__=="__main__":print(json.dumps(benchmark(),indent=2))
