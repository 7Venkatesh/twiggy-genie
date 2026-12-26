"""Public protocol, policy and web-agent integration tests with isolated SQLite."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import main


class Contract(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"REQUEST_LIMIT":"300","LLM_PROVIDER":"offline","LLM_URL":""}))
        self.enterContext(patch.object(main,"traffic",{}))
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(main,"DB",Path(tmp)/"test.sqlite"))
        main.init()
        self.c=self.enterContext(TestClient(main.app))
        self.profile=dict(city="Bengaluru",diet="nonveg",allergens=[],budget=5000)
        self.fresh()

    def fresh(self,**changes):
        response=self.c.post("/api/eval/token",json={**self.profile,**changes})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(set(response.json()),{"token"})
        self.c.headers["Authorization"]="Bearer "+response.json()["token"]

    def rpc(self,method,params):
        r=self.c.post("/mcp",json=dict(jsonrpc="2.0",id=1,method=method,params=params),
                      headers={"Accept":"application/json, text/event-stream"})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["result"]

    def call(self,name,fail=False,**kw):
        data=self.rpc("tools/call",dict(name=name,arguments=kw))
        self.assertEqual(data["isError"],fail,data)
        if not fail:
            self.assertEqual(data["structuredContent"],json.loads(data["content"][0]["text"]))
            return data["structuredContent"]

    def ask(self,text,voice=False):
        response=self.c.post("/chat",json={"text":text,"voice":voice})
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    def test_handshake(self):
        result=self.rpc("initialize",dict(protocolVersion="2025-11-25",capabilities={},clientInfo=dict(name="test",version="1")))
        self.assertIn("tools",result["capabilities"])
        self.assertEqual(self.c.post("/mcp",json=dict(jsonrpc="2.0",method="notifications/initialized")).status_code,202)
        listing=self.rpc("tools/list",{})["tools"]
        self.assertTrue(all(t["inputSchema"]["type"]==t["outputSchema"]["type"]=="object" for t in listing))
        self.assertTrue({"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"} <= {t["name"] for t in listing})
        self.assertNotIn("description",self.call("get_menu",restaurant_id="R007")["restaurant"])

    def test_profile_policy(self):
        self.fresh(diet="veg",allergens=["gluten","peanut"],budget=250)
        r=self.call("search_restaurants",diet="nonveg",max_price=800,min_rating=3.5,max_eta=120)
        self.assertTrue(r["matches"])
        self.assertTrue(all(t["rating"]>=3.5 for t in r["restaurants"]))
        for row in r["matches"]:
            item=row["items"][0]
            self.assertLessEqual(row["total"],250)
            self.assertEqual(item["diet"],"veg")
            self.assertFalse(set(item["allergens"]) & {"gluten","peanut"})
        self.assertEqual(self.c.post("/api/profile",json=self.profile).status_code,403)
        self.call("search_dishes",city="Bengaluru",diet="any",avoid=[],budget=4000,minutes=180)
        self.assertEqual(self.call("view_cart")["filters"]["budget"],250)
        self.call("add_to_cart",dish_id="D0001",fail=True)
        for field,check in [
            ("gluten",lambda d:"gluten" in d["allergens"]),
            ("diet",lambda d:d["veg_type"]=="nonveg")]:
            target=next(d for d in main.MENU.values() if check(d) and d["price"]<=230 and
                        main.STORES[d["restaurant_id"]]["city"]=="Bengaluru" and main.STORES[d["restaurant_id"]]["is_open"])
            self.call("add_to_cart",dish_id=target["id"],fail=True)

    def test_diets(self):
        for diet in ("veg","jain","eggetarian","nonveg"):
            self.fresh(diet=diet)
            meal=self.call("search_restaurants")
            self.assertTrue(meal["matches"])
            for row in meal["matches"]:
                x=row["items"][0]
                if diet=="jain":
                    self.assertTrue(main.MENU[x["id"]]["jain_friendly"])
                if diet in ("veg","jain"):
                    self.assertEqual(x["diet"],"veg")
                if diet=="eggetarian":
                    self.assertNotEqual(x["diet"],"nonveg")

    def test_two_approvals_and_cancel(self):
        self.call("add_to_cart",dish_id="D0001",quantity=6)
        self.call("place_order",fail=True)
        self.call("place_order",confirmation_id="invalid",fail=True)
        p=self.call("preview_order")
        key=p["confirmation_id"]
        with patch("main.time.time",return_value=p["expires"]+1):
            self.call("place_order",confirmation_id=key,fail=True)
        key=self.call("preview_order")["confirmation_id"]
        second=self.call("place_order",confirmation_id=key)
        self.assertTrue(second["ask_again"])
        self.assertNotEqual(key,second["confirmation_id"])
        self.call("place_order",confirmation_id=key,fail=True)
        o=self.call("place_order",confirmation_id=second["confirmation_id"])
        self.assertEqual(o["status"],"PLACED")
        self.call("place_order",confirmation_id=second["confirmation_id"],fail=True)
        auth=self.c.headers["Authorization"]
        self.fresh()
        self.call("track_order",order_id=o["order_id"],fail=True)
        self.call("cancel_order",order_id=o["order_id"],fail=True)
        self.c.headers["Authorization"]=auth
        self.assertEqual(self.call("cancel_order",order_id=o["order_id"])["status"],"CANCELLED")
        self.assertEqual(self.call("track_order",order_id=o["order_id"])["status"],"CANCELLED")
        self.assertIn("CANCELLED",self.c.get("/orders/"+o["order_id"]+"/events").text)

    def test_login_isolation_and_logout(self):
        credentials=dict(email="demo@example.test",password="example-password-42")
        reg=self.c.post("/api/signup",json=dict(credentials,profile=self.profile))
        self.assertEqual(reg.status_code,200,reg.text)
        self.c.headers["Authorization"]="Bearer "+reg.json()["token"]
        self.call("add_to_cart",dish_id="D0001")
        self.assertEqual(self.c.post("/api/logout").status_code,200)
        self.assertEqual(self.c.get("/api/profile").status_code,401)
        self.assertEqual(self.c.post("/api/login",json=dict(credentials,password="wrong-passphrase")).status_code,401)
        self.c.headers["Authorization"]="Bearer "+self.c.post("/api/login",json=credentials).json()["token"]
        self.assertEqual(self.call("view_cart")["cart"]["items"][0]["id"],"D0001")

    def test_exclusions_stream(self):
        self.fresh(city="Mumbai",budget=3000)
        response=self.c.post("/chat/stream",json={"text":"Vegetarian food without peanuts and gluten under ₹250"})
        events=[json.loads(v[6:]) for v in response.text.splitlines() if v.startswith("data: ")]
        self.assertEqual([e["tool"] for e in events if e["type"]=="tool"],["view_cart","search_restaurants"])
        self.assertEqual(events[-1]["type"],"done")
        result=events[-1]["data"]
        self.assertEqual(result["state"]["filters"]["avoid"],["gluten","peanut"])
        self.assertTrue(result["matches"])
        self.assertTrue(all(not set(x["items"][0]["allergens"])&{"gluten","peanut"} for x in result["matches"]))
        self.assertEqual(self.ask("cheapest first")["state"]["filters"]["avoid"],["gluten","peanut"])

    def test_swap_and_yes(self):
        self.fresh(city="Mumbai",budget=3000,diet="veg",allergens=["peanut"])
        self.ask("spicy vegetarian food without peanuts under 1200")
        self.ask("add first")
        cart=self.ask("make it two")["state"]["cart"]
        self.assertEqual(cart["items"][0]["quantity"],2)
        before=cart["items"][0]
        after=self.ask("swap the first for something less spicy")
        self.assertEqual(after["history"][-1]["action"],"edit",after["history"][-1])
        line=after["state"]["cart"]["items"][0]
        self.assertEqual(line["quantity"],2)
        self.assertLess(line["spice"],before["spice"])
        self.assertTrue(line["diet"]=="veg" and "peanut" not in line["allergens"])
        self.assertEqual(after["state"]["filters"]["budget"],1199)
        self.assertFalse(self.ask("yes")["state"]["last_order"])
        self.assertEqual(self.ask("checkout")["history"][-1]["action"],"preview")
        self.assertFalse(self.ask("yes",voice=True)["state"]["last_order"])
        self.ask("checkout")
        self.assertEqual(self.ask("yes")["history"][-1]["action"],"placed")
        self.ask("yes")
        self.assertEqual(len(self.c.get("/orders").json()),1)
