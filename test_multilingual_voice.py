import unittest
import test_chat
from multilingual import normalize
class NativeVoiceTest(unittest.TestCase):
    setUp=test_chat.ChatTest.setUp
    def test_native_voice(self):
        for locale,request in [
          ("te-IN","300 రూపాయల లోపు శాకాహార భోజనం వేరుశెనగలు వద్దు"),
          ("hi-IN","300 रुपये से कम शाकाहारी खाना मूंगफली नहीं"),
          ("kn-IN","300 ರೂಪಾಯಿ ಒಳಗೆ ಸಸ್ಯಾಹಾರಿ ಊಟ ಕಡಲೆಕಾಯಿ ಬೇಡ"),
          ("ml-IN","300 രൂപയ്ക്ക് താഴെ സസ്യാഹാര ഭക്ഷണം നിലക്കടല വേണ്ട"),
          ("ta-IN","300 ரூபாய்க்குள் சைவ உணவு வேர்க்கடலை வேண்டாம்"),
          ("mr-IN","300 रुपयांच्या आत शाकाहारी जेवण शेंगदाणे नको")]:
            self.c.post("/api/search_dishes",json={"budget":2000,"minutes":120})
            r=self.c.post("/chat",json={"text":request,"voice":True,"language":locale})
            self.assertEqual(r.status_code,200,r.text)
            d=r.json()
            self.assertTrue(d["matches"],(locale, d["history"][-1]))
            self.assertEqual(d["state"]["filters"]["budget"],299)
            self.assertEqual(d["state"]["filters"]["diet"],"veg")
            self.assertIn("peanut",d["state"]["filters"]["avoid"])
            self.assertTrue(d["history"][-1]["voice_reply"])
            self.assertEqual(d["history"][-1]["user"],request)
            self.assertTrue(all(x["total"]<300 for x in d["matches"]))
    def test_local_order_and_unknown(self):
        for locale,request in [("te-IN","ఆర్డర్ చేయండి"),("hi-IN","ऑर्डर करो"),("kn-IN","ಆರ್ಡರ್ ಮಾಡಿ")]:
            d=self.c.post("/chat",json={"text":request,"voice":True,"language":locale}).json()
            self.assertFalse(d["state"]["cart"]["items"])
            self.assertFalse(d["state"]["last_order"])
            self.assertEqual(d["history"][-1]["action"],"clarify")
        d=self.c.post("/chat",json={"text":"అర్థం కాని నిబంధన దోస","voice":True,"language":"te-IN"}).json()
        self.assertFalse(d["matches"])
        self.assertEqual(d["history"][-1]["action"],"clarify")

    def test_spoken_budget_and_heat(self):
        self.c.post("/api/search_dishes",json={"city":"Hyderabad","budget":2000,"minutes":120})
        d=self.c.post("/chat",json={"text":"300 rupees spicy hot biryani","voice":True,"language":"en-IN"}).json()
        self.assertEqual(d["state"]["filters"]["budget"],300)
        self.assertEqual(d["state"]["filters"]["spice"],4)
        self.assertEqual(d["query"],"biryani")
        self.assertTrue(d["matches"])
        self.assertTrue(all(r["total"]<=300 and r["items"][0]["spice"]>=4 for r in d["matches"]))
