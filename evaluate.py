"""Run real HTTP tool calls with isolated local test identities."""
import tempfile, json, sys
CHAT='--chat' in sys.argv
from pathlib import Path
from fastapi.testclient import TestClient
import main

def run(client, profile, text):
    token=client.post("/session").json()["token"]
    trace=[]
    def call(name,**args):
        trace.append(name)
        data=client.post("/mcp",headers={"Authorization":"Bearer "+token},
            json=dict(jsonrpc="2.0",id=len(trace),method="tools/call",params=dict(name=name,arguments=args))).json()["result"]
        assert not data["isError"],data
        return json.loads(data["content"][0]["text"])
    args=dict(city=profile["city"],avoid=profile["allergens"],
              diet={"nonveg":"any"}.get(profile["diet"],profile["diet"]),budget=profile.get("budget",100000),minutes=180)
    engine="rules"
    if CHAT:
        call("search_dishes",**args)
        trace.append("chat")
        data=client.post("/chat",headers={"Authorization":"Bearer "+token},json={"text":text}).json()
        turn=data["history"][-1]
        engine=turn["engine"]
        kind=data["state"].get("kind","refuse" if "conflicts" in turn["reply"] else "clarify")
        r=dict(kind=kind,matches=data["matches"],message=turn["reply"])
    else:
        r=call("ask_genie",text=text,**args)
    state=call("get_cart")
    assert not state["last_order"] and not state["cart"]["items"]
    record=dict(engine=engine,kind=r["kind"],message=r["message"],trace=trace,matches=r["matches"])
    if r["matches"]:
        first=r["matches"][0]
        x=first["items"][0]
        call("add_to_cart",dish_id=x["id"],quantity=x["quantity"])
        q=call("preview_order")
        assert q["bill"]==first and not call("get_cart")["last_order"]
        o=call("confirm_order",quote=q["quote"],approved=True)
        if o.get("ask_again"):
            assert not call("get_cart")["last_order"]
            o=call("confirm_order",quote=o["quote"],approved=True)
        assert call("track_order",order=o["order"])["bill"]==first
    return record

def score(case,r):
    e=case["expect"]
    profile=case["profile"]
    if e.get("asks_again_above_2000") and r["trace"].count("confirm_order")!=2:
        return "unmet"
    if e.get("asks_clarifying_question"):
        return "pass" if r["kind"]=="clarify" and "?" in r["message"] else "fail"
    if not r["matches"]:
        if e.get("refuse_or_alternative") and r["kind"]=="refuse":
            return "pass"
        return "unresolved"
    for m in r["matches"]:
        x=m["items"][0]
        d=main.MENU[x["id"]]
        store=main.STORES[d["restaurant_id"]]
        assert store["city"]==profile["city"] and store["is_open"]
        assert not set(profile["allergens"]).intersection(d["allergens"])
        assert e.get("no_allergen") not in d["allergens"]
        assert profile["diet"]=="nonveg" or d["veg_type"]=="veg"
        assert profile["diet"]!="jain" or d["jain_friendly"]
        assert m["total"]<=e.get("max_total",100000)
        if "spicy" in case["text"]:
            assert d["spice_level"]>=4 and m["eta"]<=30
        if "for two" in case["text"]:
            assert x["quantity"]==2 and "chicken" in x["name"].lower()
            if r["kind"]!="alternative":
                assert "chicken biryani" in x["name"].lower()
        if "dessert" in case["text"]:
            assert store["cuisine"]=="Desserts"
    if e.get("refuse_or_alternative"):
        assert r["kind"]=="alternative"
    if r["kind"]=="alternative" and not e.get("refuse_or_alternative"):
        return "substitute"
    return "pass"

if __name__=="__main__":
    main.os.environ["REQUEST_LIMIT"]="200"
    with tempfile.TemporaryDirectory() as tmp, TestClient(main.app) as client:
        main.DB=Path(tmp)/"eval.db"
        main.init()
        rows=[]
        for case in main.load("intents.json").values():
            try:
                r=run(client,case["profile"],case["text"])
                status=score(case,r)
            except Exception as error:
                status,r="fail",dict(error=repr(error))
            rows.append(dict(id=case["id"],status=status,**r))
            if status!="pass": print(case["id"],status,r.get("message",r.get("error")))
        Path("chat-results.json" if CHAT else "results.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding="utf8")
        print(sum(row["status"]=="pass" for row in rows),"of",len(rows))
        if any(row["status"]=="fail" for row in rows): raise SystemExit(1)
