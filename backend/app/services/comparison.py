"""Compare saved observations, without attributing causality or declaring a fix."""
def compare_reports(baseline_meta, baseline, current_meta, current):
    def metrics(report):
        stats = report["stats"]
        return {
            "records": stats["total"],
            "errors": stats["errors"],
            "warnings": stats["warnings"],
            "error_rate": round(100 * stats["errors"] / stats["total"], 4) if stats["total"] else None,
            "anomalous_windows": report["anomalies"]["anomaly_count"],
        }
    before, after = metrics(baseline), metrics(current)
    delta = {key: round(after[key] - before[key], 4)
             if after[key] is not None and before[key] is not None else None
             for key in before}
    old = {h["key"]: h for h in baseline["hypotheses"]}
    new = {h["key"]: h for h in current["hypotheses"]}
    signatures = [
        {"key": key, "title": (new.get(key) or old[key])["title"],
         "baseline_matches": old[key]["matches"] if key in old else 0,
         "current_matches": new[key]["matches"] if key in new else 0,
         "status": "observed_in_both" if key in old and key in new else
                   "newly_reported" if key in new else "not_reported_in_current"}
        for key in sorted(old.keys() | new.keys())
    ]
    return {"baseline": baseline_meta, "current": current_meta, "before": before, "after": after,
            "delta": delta, "signatures": signatures,
            "note": "Saved batches may differ in workload, duration and size. Error-rate change is in percentage points. Signature absence is not proof of resolution; only ranked hypotheses are compared."}
