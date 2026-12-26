import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main
from planner import Plan

class ChatTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(main,"traffic",{}))
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(main,"DB",Path(tmp.name)/"demo.sqlite"))
        self.enterContext(patch.dict(os.environ,{"LLM_URL":"","REQUEST_LIMIT":"200"}))
        main.init()
        self.c=self.enterContext(TestClient(main.app))
        self.c.headers["Authorization"]="Bearer "+self.c.post("/session").json()["token"]
        self.c.post("/api/search_dishes",json={"budget":2000,"minutes":120})

    def ask(self,text):
        r=self.c.post("/chat",json={"text":text})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def test_session(self):
        self.assertEqual(self.ask("make it two")["matches"],[])
        a=self.ask("dosa")
        self.assertTrue(a["matches"])
        self.assertTrue(all("dosa" in x["items"][0]["name"].lower() for x in a["matches"]))
        b=self.ask("make it two")
        self.assertEqual(b["quantity"],2)
        c=self.ask("cheapest first")
        totals=[x["total"] for x in c["matches"]]
        self.assertEqual(totals,sorted(totals))
        self.assertEqual(c["quantity"],2)
        self.assertEqual(self.ask("add the first one")["state"]["cart"]["total"],totals[0])
        self.assertFalse(self.ask("confirm order")["state"]["last_order"])
        self.assertEqual(len(self.c.get("/chat").json()["history"]),6)
        self.c.headers["Authorization"]="Bearer "+self.c.post("/session").json()["token"]
        self.assertEqual(self.c.get("/chat").json()["history"],[])

    def test_locks(self):
        self.c.post("/api/search_dishes",json={"diet":"veg","avoid":["peanut"],"budget":500,"minutes":90})
        with patch("planner.model_plan",return_value=Plan(action="search",query="dosa",quantity=2,budget=9999)):
            a=self.ask("dosa")
            self.assertEqual(a["quantity"],1)
            self.assertTrue(a["matches"])
            self.assertEqual(a["state"]["filters"]["budget"],500)
            self.assertEqual(a["state"]["filters"]["diet"],"veg")
            self.assertIn("peanut",a["state"]["filters"]["avoid"])
        self.assertEqual(self.ask("peanut chikki")["matches"],[])

    def test_http(self):
        self.assertEqual(self.c.get("/health").json()["dishes"],3000)
        self.assertEqual(self.c.post("/chat",json={"text":"dosa"},headers={"Origin":"https://invalid.example"}).status_code,403)
        self.assertEqual(self.c.get("/chat",headers={"Authorization":"Bearer fake"}).status_code,401)
        self.assertEqual(self.c.get("/static/app.js").status_code,200)
        self.assertEqual(self.c.post("/chat",json={"text":"x"*501}).status_code,422)
    def test_full_rankings(self):
        self.ask("vegetarian dosa under 1000")
        self.ask("make it two")
        pool=None
        for text,key,metric in [
            ("sort by price from high to low","expensive",lambda m:-m["total"]),
            ("cheapest first","price",lambda m:m["total"]),
            ("sort by delivery time","eta",lambda m:m["eta"]),
            ("highest rated","rating",lambda m:-m["items"][0]["rating"])]:
            with patch("planner.model_plan",side_effect=AssertionError("unexpected model call")):
                r=self.ask(text)
            b=self.c.get("/browse").json()
            rows=b["rows"]
            self.assertGreater(len(rows),4)
            self.assertEqual(b["sort"],key)
            self.assertEqual([m["items"] for m in rows[:8]],[m["items"] for m in r["matches"]])
            self.assertEqual(list(map(metric,rows)),sorted(map(metric,rows)))
            ids=set()
            for m in rows:
                x=m["items"][0]
                self.assertEqual(x["quantity"],2)
                self.assertIn("dosa",x["name"].lower())
                self.assertEqual(x["diet"],"veg")
                self.assertEqual(m["total"],x["price"]*2+20)
                self.assertLess(m["total"],1000)
                ids.add(x["id"])
            if pool is not None:self.assertEqual(ids,pool)
            pool=ids

    def test_first_turn_sort(self):
        r=self.ask("sort by price")
        self.assertEqual(r["sort"],"price")
        self.assertTrue(r["matches"])
        self.assertEqual(self.ask("make it two")["sort"],"price")

    def test_address_and_tracking(self):
        self.c.post("/api/search_dishes",json=dict(city="Bengaluru",lat=12.95,lng=77.59,address="Home",minutes=180,budget=3000))
        def call(name,**args):
            return self.c.post("/api/"+name,json=args)
        first=self.c.get("/browse").json()["rows"][0]["items"][0]
        self.assertEqual(call("add_to_cart",dish_id=first["id"]).status_code,200)
        quote=call("preview_order").json()["quote"]
        call("search_dishes",city="Bengaluru",lat=12.97,lng=77.58,address="Work",minutes=180,budget=3000)
        self.assertEqual(call("confirm_order",quote=quote,approved=True).status_code,422)
        order=call("confirm_order",quote=call("preview_order").json()["quote"],approved=True).json()["order"]
        call("search_dishes",city="Mumbai",lat=19.1,lng=72.85,address="New home")
        hist=self.c.get("/orders").json()
        self.assertEqual(hist[0]["bill"]["destination"]["address"],"Work")
        self.assertEqual(hist[0]["bill"]["destination"]["city"],"Bengaluru")
        for seconds,expected in [(1,"PLACED"),(6,"ACCEPTED"),(12,"PREPARING"),(25,"OUT_FOR_DELIVERY"),(31,"DELIVERED")]:
            with patch("main.time.time",return_value=hist[0]["created"]+seconds):
                r=call("track_order",order=order).json()
                self.assertEqual(r["status"],expected)
                if seconds==25:self.assertAlmostEqual(r["progress"],.5)
        self.c.headers["Authorization"]="Bearer "+self.c.post("/session").json()["token"]
        self.assertEqual(self.c.get("/orders").json(),[])
        self.assertEqual(call("track_order",order=order).status_code,422)

    def test_six_cities(self):
        for city,(lat,lng) in main.CENTRES.items():
            self.c.post("/api/search_dishes",json=dict(city=city,lat=lat,lng=lng,budget=3000,minutes=90))
            data=self.c.get("/browse").json()
            self.assertTrue(data["rows"])
            for row in data["rows"]:
                self.assertEqual(row["destination"]["city"],city)
                self.assertEqual(row["total"],row["items"][0]["price"]+20)
                self.assertLessEqual(row["eta"],90)
    def test_voice_sequence(self):
        def voice(t):
            return self.c.post("/chat",json={"text":t,"voice":True}).json()
        with patch("planner.model_plan",side_effect=AssertionError("unexpected model")):
            r=voice("Show me vegetarian food under three hundred rupees, no peanuts.")
            self.assertTrue(r["matches"])
            f=r["state"]["filters"]
            self.assertEqual((f["budget"],f["diet"],f["avoid"]),(299,"veg",["peanut"]))
            r=voice("Only four stars and above.")
            self.assertEqual(r["state"]["filters"]["min_rating"],4)
            r=voice("Deliver within forty five minutes, fastest first.")
            self.assertEqual(r["sort"],"eta")
            self.assertEqual(r["state"]["filters"]["minutes"],45)
            rows=self.c.get("/browse").json()["rows"]
            self.assertTrue(rows)
            self.assertEqual([m["eta"] for m in rows],sorted(m["eta"] for m in rows))
            for m in rows:
                x=m["items"][0]
                self.assertLess(m["total"],300)
                self.assertLessEqual(m["eta"],45)
                self.assertGreaterEqual(x["rating"],4)
                self.assertNotIn("peanut",x["allergens"])
                self.assertEqual(x["diet"],"veg")
            for t in ("add the first one","confirm order","pay"):
                r=voice(t)
                self.assertEqual(r["state"]["cart"]["items"],[])
                self.assertIsNone(r["state"]["last_order"])

    def test_voice_quantity(self):
        for text in ["Dosa under one thousand rupees","Make it two","Sort by price from low to high"]:
            r=self.c.post("/chat",json=dict(voice=True,text=text)).json()
        self.assertEqual(r["quantity"],2)
        self.assertEqual(r["sort"],"price")
        self.assertEqual(r["state"]["filters"]["budget"],999)
        self.assertTrue(r["matches"])
        self.assertTrue(all("dosa" in m["items"][0]["name"].lower() for m in r["matches"]))

    def test_independent_search_replaces_chat_constraints(self):
        self.c.post("/api/search_dishes",json={"city":"Hyderabad","budget":3000,"minutes":90})
        def voice(t):
            r=self.c.post("/chat",json={"text":t,"voice":True})
            self.assertEqual(r.status_code,200,r.text)
            return r.json()
        for text,budget,diet,query in [
            ("veg meals under 500",499,"veg",None),
            ("dosa under 200",199,"any","dosa"),
            ("dosa under 400",399,"any","dosa"),
            ("chicken biryani under 500",499,"any","chicken biryani")]:
            r=voice(text)
            f=r["state"]["filters"]
            self.assertEqual((f["budget"],f["diet"]),(budget,diet),text)
            if query:self.assertIn(query,f["query"])
            self.assertTrue(all(m["total"]<=budget for m in r["matches"]))
        self.assertTrue(r["matches"])
        self.assertTrue(all("chicken biryani" in m["items"][0]["name"].lower() for m in r["matches"]))
        self.assertEqual(self.c.get("/orders").json(),[])
        self.assertFalse(r["state"]["cart"]["items"])

    def test_new_named_dish_resets_only_transient_filters(self):
        self.c.post("/api/search_dishes",json={"city":"Hyderabad","budget":3000,"minutes":90,"avoid":["soy"]})
        for text in ["spicy vegetarian dosa under 1000 no peanuts","make it two","only four stars and above","deliver within 45 minutes","cheapest first"]:
            r=self.ask(text)
        f=r["state"]["filters"]
        self.assertEqual((f["budget"],f["diet"],f["spice"],f["min_rating"],f["minutes"],r["quantity"],r["sort"]),(999,"veg",4,4,45,2,"price"))
        r=self.ask("chicken biryani under 500")
        f=r["state"]["filters"]
        self.assertEqual((f["budget"],f["diet"],f["spice"],f["min_rating"],f["minutes"],r["quantity"],r["sort"]),(499,"any",0,0,90,1,"rating"))
        self.assertEqual(f["avoid"],["peanut","soy"])
        self.assertTrue(all(not set(m["items"][0]["allergens"])&{"peanut","soy"} and m["total"]<500 for m in r["matches"]))

    def test_baseline_and_explicit_budget(self):
        self.c.post("/api/search_dishes",json={"diet":"veg","budget":1600,"minutes":75,"min_rating":3.5,"spice":2,"avoid":["peanut"]})
        with patch("planner.model_plan",return_value=Plan(action="search",query="dosa",budget=9999,diet="any",quantity=9)):
            r=self.ask("dosa under 500")
            self.assertEqual(r["state"]["filters"]["budget"],499)
            r=self.ask("dosa under 900")
            self.assertEqual(r["state"]["filters"]["budget"],899)
            r=self.ask("paneer")
        f=r["state"]["filters"]
        self.assertEqual((f["budget"],f["diet"],f["minutes"],f["min_rating"],f["spice"],f["avoid"],r["quantity"]),(1600,"veg",75,3.5,2,["peanut"],1))
        self.assertTrue(all(m["total"]<=1600 and m["items"][0]["diet"]=="veg" for m in r["matches"]))
        r=self.ask("under 400")
        self.assertEqual(r["state"]["filters"]["budget"],399)
        self.assertEqual(r["query"],"paneer")
