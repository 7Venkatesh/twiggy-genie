import unittest
from test_chat import ChatTest
from multilingual import normalize
class NativeVoiceTest(ChatTest):
    def test_native_voice(self):
        for locale,request in [
          ("te-IN","300 రూపాయల లోపు శాకాహార భోజనం వేరుశెనగలు వద్దు"),
          ("hi-IN","300 रुपये से कम शाकाहारी खाना मूंगफली नहीं"),
          ("kn-IN","300 ರೂಪಾಯಿ ಒಳಗೆ ಸಸ್ಯಾಹಾರಿ ಊಟ ಕಡಲೆಕಾಯಿ ಬೇಡ")]:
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
