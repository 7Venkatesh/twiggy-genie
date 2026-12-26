import unittest
import test_chat
from multilingual import normalize
class NativeVoiceTest(unittest.TestCase):
    setUp=test_chat.ChatTest.setUp
    def test_native_voice_rejected_and_text_compatible(self):
        self.c.post("/api/search_dishes",json={"budget":2000,"minutes":120})
        for locale in ("te-IN","hi-IN","kn-IN","ml-IN","ta-IN","mr-IN"):
            r=self.c.post("/chat",json={"text":"biryani","voice":True,"language":locale})
            self.assertEqual(r.status_code,422,r.text)
        self.assertEqual(self.c.get("/chat").json()["history"],[])
        r=self.c.post("/chat",json={"text":"vegetarian food under 300","voice":True,"language":"en-IN"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["state"]["filters"]["budget"],299)
        self.assertEqual(r.json()["state"]["filters"]["diet"],"veg")
    def test_english_voice_cannot_order(self):
        d=self.c.post("/chat",json={"text":"confirm order","voice":True,"language":"en-IN"}).json()
        self.assertFalse(d["state"]["cart"]["items"])
        self.assertFalse(d["state"]["last_order"])
        self.assertEqual(d["history"][-1]["action"],"clarify")

    def test_spoken_budget_and_heat(self):
        self.c.post("/api/search_dishes",json={"city":"Hyderabad","budget":2000,"minutes":120})
        d=self.c.post("/chat",json={"text":"300 rupees spicy hot biryani","voice":True,"language":"en-IN"}).json()
        self.assertEqual(d["state"]["filters"]["budget"],300)
        self.assertEqual(d["state"]["filters"]["spice"],4)
        self.assertEqual(d["query"],"biryani")
        self.assertTrue(d["matches"])
        self.assertTrue(all(r["total"]<=300 and r["items"][0]["spice"]>=4 for r in d["matches"]))
