"""Deterministic unsupervised anomaly detection on log windows."""
from collections import Counter
from sklearn.ensemble import IsolationForest

def score_windows(events):
    # Input-order windows preserve trace order even when timestamps are missing.
    # Use 20 events/window (or 5 for smaller batches); no fabricated wall-clock bins.
    span=20 if len(events)>=160 else 5
    windows=[]
    for start in range(0,len(events),span):
        rows=events[start:start+span]
        errors=sum(e["level"] in ("ERROR","CRITICAL") for e in rows)
        warnings=sum(e["level"]=="WARNING" for e in rows)
        distinct=len({e["template"] for e in rows})
        frequent=max(Counter(e["template"] for e in rows).values())
        windows.append({"start":start+1,"end":start+len(rows),"errors":errors,"warnings":warnings,"size":len(rows),"distinct":distinct,"repeat_ratio":frequent/len(rows)})
    if len(windows)<6:
        return {"method":"insufficient_data","window_size":span,"windows":[dict(w,score=None,anomaly=False) for w in windows],"anomaly_count":0,"note":"At least six windows are required for Isolation Forest."}
    X=[[w["errors"]/w["size"],w["warnings"]/w["size"],w["distinct"]/w["size"],w["repeat_ratio"]] for w in windows]
    forest=IsolationForest(n_estimators=100,contamination="auto",random_state=42,n_jobs=1)
    forest.fit(X)
    flags=forest.predict(X)
    scores=forest.decision_function(X)
    result=[dict(w,score=round(float(-s),4),anomaly=bool(flag==-1)) for w,s,flag in zip(windows,scores,flags)]
    return {"method":"isolation_forest","window_size":span,"windows":result,"anomaly_count":sum(w["anomaly"] for w in result),"note":"Unsupervised relative anomalies; not calibrated failure probabilities."}
