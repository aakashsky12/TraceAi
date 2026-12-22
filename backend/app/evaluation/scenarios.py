"""Synthetic controlled incidents (not production data)."""
from datetime import datetime,timezone,timedelta

SCENARIOS={
    "pool":("database_pool","sqlalchemy.exc.TimeoutError: QueuePool limit reached, connection pool exhausted","database.py","from sqlalchemy import create_engine\nengine = create_engine(DB_URL, pool_size=5)\ndef get_session():\n    return Session(engine)\n# Connection pool timeout; review session cleanup."),
    "network":("upstream_timeout","httpx.ReadTimeout: upstream inventory service timeout","inventory.py","import httpx\ndef fetch_inventory():\n    return httpx.get(INVENTORY_URL, timeout=2)\n# upstream inventory service timeout"),
    "memory":("memory","MemoryError: out of memory during processing","processor.py","def process(rows):\n    result = list(rows)\n    return result\n# MemoryError during processing"),
    "dependency":("missing_dependency","ModuleNotFoundError: No module named 'requests'","client.py","import requests\ndef request():\n    return requests.get(URL)"),
    "database":("database_connection","OperationalError: could not connect to server database connection refused","db.py","def open_database():\n    return connect(DB_URL)\n# OperationalError database connection refused"),
    "auth":("auth","JWT expired: unauthorized HTTP 401","auth.py","def verify(token):\n    return jwt.decode(token, KEY, algorithms=['HS256'])\n# jwt expired unauthorized"),
}
def demo(scenario="pool"):
    key,msg,path,code=SCENARIOS[scenario]
    base=datetime(2026,1,1,tzinfo=timezone.utc)
    rows=[]
    for i in range(240):
        failed=180<=i<200
        rows.append({"timestamp":(base+timedelta(seconds=i*2)).isoformat(),"level":"ERROR" if failed else "INFO","service":"demo-api","message":msg if failed else "Request completed successfully"})
    return key,rows,[{"path":path,"content":code}]
