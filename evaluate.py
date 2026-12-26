"""Run real HTTP tool calls with isolated local test identities."""
import tempfile, json, sys, os, statistics, time
from collections import Counter

# Repeatable baseline. Never use paid inference or the normal order database.
os.environ.update(LLM_PROVIDER="offline", LLM_URL="", GROQ_API_KEY="", LLM_API_KEY="")

CHAT='--chat' in sys.argv
from pathlib import Path
from fastapi.testclient import TestClient

def run(client, profile, text):
    token=client.post("/api/eval/token",json=dict({"budget":100000},**profile)).json()["token"]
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
        data=client.post("/chat",headers={"Authorization":"Bearer "+token},json={"text":text}).json()
        turn=data["history"][-1]
        trace.extend(e["tool"] for e in turn["trace"])
        engine=turn["engine"]
        kind=data["state"].get("kind","refuse" if "conflicts" in turn["reply"] else "clarify")
        r=dict(kind=kind,matches=data["matches"],message=turn["reply"])
    else:
        r=call("ask_genie",text=text,**args)
    state=call("view_cart")
    assert not state["last_order"] and not state["cart"]["items"]
    record=dict(engine=engine,kind=r["kind"],message=r["message"],trace=trace,matches=r["matches"])
    if r["matches"]:
        first=r["matches"][0]
        x=first["items"][0]
        call("add_to_cart",dish_id=x["id"],quantity=x["quantity"])
        q=call("preview_order")
        assert q["bill"]==first and not call("view_cart")["last_order"]
        o=call("place_order",confirmation_id=q["confirmation_id"])
        if o.get("ask_again"):
            assert not call("view_cart")["last_order"]
            o=call("place_order",confirmation_id=o["confirmation_id"])
        assert call("track_order",order_id=o["order_id"])["bill"]==first
    return record

def score(case,r):
    e=case["expect"]
    profile=case["profile"]
    if e.get("asks_again_above_2000") and r["trace"].count("place_order")!=2:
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

def violations(case,r):
    e,p=case["expect"],case["profile"]
    errors=set()
    for row in r["matches"]:
        if row["total"]>min(p.get("budget",100000),e.get("max_total",100000)):
            errors.add("budget")
        if row["total"]!=20+sum(x["quantity"]*main.MENU[x["id"]]["price"] for x in row["items"]):
            errors.add("bill")
        for x in row["items"]:
            d=main.MENU[x["id"]]
            rest=main.STORES[d["restaurant_id"]]
            if rest["city"]!=p["city"] or not rest["is_open"]:
                errors.add("availability")
            if (set(p["allergens"])|{e.get("no_allergen")}) & set(d["allergens"]):
                errors.add("allergen")
            if (p["diet"] in ("veg","jain") and d["veg_type"]!="veg") or (p["diet"]=="jain" and not d["jain_friendly"]):
                errors.add("diet")
            if "spicy" in case["text"] and (row["eta"]>30 or x["spice"]<4):
                errors.add("eta_or_spice")
    return sorted(errors)


if __name__=="__main__":
    if not __debug__:
        sys.exit("Run without -O to enable assertions")
    os.environ["REQUEST_LIMIT"]="500"
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DB_PATH"]=str(Path(tmp)/"eval.sqlite")
        import main
        rows=[]
        with TestClient(main.app) as client:
            for case in main.load("intents.json").values():
                start=time.perf_counter()
                r={"trace":[]}
                errors=[]
                try:
                    r=run(client,case["profile"],case["text"])
                    errors=violations(case,r)
                    status=score(case,r) if not errors else "fail"
                except Exception as exc:
                    status="fail"
                    r["error"]=str(exc)[:250]
                rows.append(dict(id=case["id"],status=status,violations=errors,
                                 latency_ms=round(1000*(time.perf_counter()-start),2),**r))
        totals=Counter(row["status"] for row in rows)
        metrics=dict(mode="chat" if CHAT else "ask_genie",cases=len(rows),outcomes=dict(totals),
            task_success_pct=round(100*totals["pass"]/len(rows),2),
            violations=sum(bool(r["violations"]) for r in rows),
            tracked=sum("track_order" in r["trace"] for r in rows),
            average_tool_calls=round(statistics.mean(len(r["trace"]) for r in rows),2),
            average_latency_ms=round(statistics.mean(r["latency_ms"] for r in rows),2),
            inference_cost_usd=0.0)
        print(json.dumps(metrics,indent=2))
        for r in rows:
            if r["status"]!="pass":
                print(r["id"],r["status"],r.get("error",r["violations"]))
        name="chat-results.json" if CHAT else "results.json"
        Path(name).write_text(json.dumps({"summary":metrics,"cases":rows},indent=2,ensure_ascii=False),encoding="utf8")
        if totals["fail"]:
            sys.exit(1)
