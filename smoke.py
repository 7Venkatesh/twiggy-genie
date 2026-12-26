from fastapi.testclient import TestClient
import tempfile, main
from pathlib import Path
with tempfile.TemporaryDirectory() as d,TestClient(main.app) as c:
    main.DB=Path(d)/"test.db"
    main.init()
    c.headers["Authorization"]="Bearer "+c.post("/session").json()["token"]
    c.post("/api/search_dishes",json=dict(city="Mumbai",budget=1400,minutes=90))
    for t in ["Mujhe chicken biryani chahiye","make it two","cheapest first","add the first one","confirm order","what is in my bag?"]:
        r=c.post("/chat",json={"text":t}).json()
        print(t,r["history"][-1],r.get("query"),r.get("quantity"),r["state"]["cart"]["total"],flush=True)

