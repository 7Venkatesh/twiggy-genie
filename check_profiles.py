"""Profile-level regression checks only. No natural-language agent is involved."""
import json
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import main

def run():
    intents=json.loads((main.ROOT/"intents.json").read_text(encoding="utf8"))
    with tempfile.TemporaryDirectory() as temp:
        main.DB=Path(temp)/"profiles.db"
        main.init()
        client=TestClient(main.app)
        counts=[]
        for case in intents:
            p=case["profile"]
            token=client.post("/session").json()["token"]
            args=dict(city=p["city"],diet="any" if p["diet"]=="nonveg" else p["diet"],
                      avoid=p["allergens"],budget=p.get("budget",5000),minutes=180)
            r=client.post("/mcp",headers={"Authorization":"Bearer "+token},
                json=dict(jsonrpc="2.0",id=case["id"],method="tools/call",
                          params=dict(name="search_dishes",arguments=args))).json()["result"]
            assert not r["isError"]
            matches=json.loads(r["content"][0]["text"])["matches"]
            assert matches,case["id"]
            counts.append(len(matches))
            for m in matches:
                d=main.MENU[m["items"][0]["id"]]
                store=main.STORES[d["restaurant_id"]]
                assert store["is_open"] and store["city"]==p["city"]
                assert not set(d["allergens"]).intersection(p["allergens"])
                assert p["diet"]=="nonveg" or d["veg_type"]=="veg"
                assert p["diet"]!="jain" or d["jain_friendly"]
                assert m["total"]<=args["budget"]
        print(len(counts),"profile searches checked,",sum(counts),"returned rows including repeats")
        print("No text or expected agent behaviours evaluated.")
if __name__=="__main__":
    run()
