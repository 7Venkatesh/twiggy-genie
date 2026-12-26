import unittest,os
from unittest.mock import patch
from fastapi.testclient import TestClient
from pathlib import Path
from tempfile import TemporaryDirectory
import main
class TranslationTest(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(main,"DB",Path(tmp)/"demo.sqlite"))
        self.enterContext(patch.dict(os.environ,{"LLM_PROVIDER":"","LLM_URL":"","REQUEST_LIMIT":"200"}))
        main.init()
        self.c=self.enterContext(TestClient(main.app));self.c.headers["Authorization"]="Bearer "+self.c.post("/session").json()["token"]
        self.c.post("/api/search_dishes",json={"city":"Hyderabad","budget":2000,"minutes":120})
    def test_translation_then_filter(self):
        original="నాకు 500 రూపాయల లోపు కారంగా ఉన్న బిర్యానీ కావాలి"
        expected="Find spicy biryani under 500 rupees"
        with patch("planner.translate_text",return_value=expected) as translate:
            r=self.c.post("/voice/translate",json={"text":original,"language":"te-IN"}).json()
            self.assertEqual(r["english"],expected);translate.assert_called_once()
        self.assertEqual(self.c.get("/chat").json()["history"],[])
        r=self.c.post("/chat",json={"text":r["english"],"original_text":original,"voice":False,"language":"te-IN"})
        self.assertEqual(r.status_code,200,r.text);d=r.json()
        self.assertEqual(d["history"][-1]["user"],original)
        self.assertEqual(d["history"][-1]["english"],expected)
        self.assertEqual(d["state"]["filters"]["budget"],499)
        self.assertEqual(d["state"]["filters"]["spice"],4)
        self.assertTrue(d["matches"])
        self.assertTrue(all(x["total"]<500 and x["items"][0]["spice"]>=4 for x in d["matches"]))
    def test_unknown_needs_translation(self):
        with patch("planner.translate_text",return_value=None):
            self.assertEqual(self.c.post("/voice/translate",json={"text":"నాకు అర్థం కాని మాట","language":"te-IN"}).status_code,422)
        self.assertEqual(self.c.get("/chat").json()["history"],[])
