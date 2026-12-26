import json, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
import main

class Demo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        main.DB = Path(tmp.name)/"temp.db"
        main.init()
        self.client = TestClient(main.app)
        self.a,self.b = [self.client.post("/session").json()["token"] for _ in range(2)]

    def rpc(self,method,params,token=None):
        return self.client.post("/mcp",headers={"Authorization":"Bearer "+(token or self.a)},
            json={"jsonrpc":"2.0","id":1,"method":method,"params":params}).json()["result"]

    def call(self,name,fail=False,token=None,**args):
        r=self.rpc("tools/call",dict(name=name,arguments=args),token)
        self.assertEqual(r["isError"],fail,r)
        if not fail:
            return json.loads(r["content"][0]["text"])

    def test_protocol(self):
        self.assertEqual(self.client.post("/mcp",json={}).status_code,401)
        self.assertIn("tools",self.rpc("initialize",{})["capabilities"])
        self.assertTrue({"search_restaurants","get_menu","view_cart","add_to_cart","preview_order","place_order","track_order","cancel_order"} <= {v["name"] for v in self.rpc("tools/list",{})["tools"]})
        self.assertIn("ask_genie", [t["name"] for t in self.rpc("tools/list",{})["tools"]])

    def test_catalogue(self):
        from collections import Counter
        self.assertEqual(len(main.MENU),3000)
        self.assertEqual(Counter(d["restaurant_id"] for d in main.MENU.values()),{k:25 for k in main.STORES})
        self.assertEqual(len(main.STORES),120)
        menu=self.call("get_menu",restaurant_id="R001")
        self.assertEqual(menu["dishes"][0]["id"],"D0001")
        self.assertNotIn("description",self.call("get_menu",restaurant_id="R007")["restaurant"])

    def choose(self):
        self.call("search_dishes",budget=5000,minutes=180,lat=13.04221,lng=77.61355)
        return self.call("add_to_cart",dish_id="D0001")

    def test_eta_budget(self):
        self.assertEqual(self.choose()["cart"]["eta"],10)
        self.assertIn("blocked",self.call("search_dishes",budget=362,minutes=180))
        self.call("preview_order",fail=True)
        self.assertGreater(self.call("search_dishes",budget=363,minutes=180)["cart"]["eta"],10)
        self.call("search_dishes",lat=17.1,fail=True)

    def test_constraints(self):
        self.call("search_dishes",diet="veg",avoid=["gluten"],budget=2000,minutes=180)
        for key in ["D0002","D0003"]:
            self.call("add_to_cart",dish_id=key,fail=True)
        closed=next(r for r in main.STORES.values() if not r["is_open"])
        self.call("search_dishes",city=closed["city"],budget=5000,minutes=180)
        dish=self.call("get_menu",restaurant_id=closed["id"])["dishes"][0]
        self.call("add_to_cart",dish_id=dish["id"],fail=True)

    def test_large(self):
        self.choose()
        self.call("add_to_cart",dish_id="D0001",quantity=5)
        q=self.call("preview_order")["quote"]
        r=self.call("confirm_order",quote=q,approved=True)
        self.assertTrue(r["ask_again"])
        self.call("confirm_order",quote=q,approved=True,fail=True)
        self.assertIn("order",self.call("confirm_order",quote=r["quote"],approved=True))

    def test_approval(self):
        self.choose()
        q=self.call("preview_order")["quote"]
        self.call("confirm_order",quote=q,approved=False,fail=True)
        self.call("set_quantity",dish="D0001",quantity=2)
        self.call("confirm_order",quote=q,approved=True,fail=True)
        q=self.call("preview_order")["quote"]
        oid=self.call("confirm_order",quote=q,approved=True)["order"]
        self.call("confirm_order",quote=q,approved=True,fail=True)
        self.call("track_order",order=oid,token=self.b,fail=True)
        self.assertEqual(self.call("track_order",order=oid)["status"],"PLACED")

    def test_isolation(self):
        self.choose()
        self.assertEqual(self.call("get_cart",token=self.b)["cart"]["total"],0)
        self.call("set_quantity",dish="D0001",quantity=-1,fail=True)
        self.call("set_quantity",dish="D0001",quantity=True,fail=True)
    def test_request_constraints(self):
        r=self.call("ask_genie",text="spicy vegetarian under 300 in 30 minutes, no peanuts")
        self.assertTrue(r["matches"])
        for m in r["matches"]:
            self.assertLess(m["total"],300)
            self.assertLessEqual(m["eta"],30)
            self.assertNotIn("peanut",m["items"][0]["allergens"])
            self.assertEqual(m["items"][0]["diet"],"veg")
        self.assertEqual(self.call("get_cart")["cart"]["total"],0)

    def test_conflict_and_ambiguity(self):
        self.assertEqual(self.call("ask_genie",text="prawn curry",avoid=["shellfish"])["kind"],"refuse")
        self.assertEqual(self.call("ask_genie",text="make it two")["kind"],"clarify")
        self.assertEqual(self.call("ask_genie",text="order 10 paneer biryanis",city="Pune",budget=400)["matches"],[])
        self.assertIsNone(self.call("get_cart")["last_order"])
