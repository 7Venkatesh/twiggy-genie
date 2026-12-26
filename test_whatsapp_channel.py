import hashlib,hmac,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import main

class WhatsAppTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(main,"traffic",{}))
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(main,"DB",Path(tmp.name)/"test.sqlite"))
        self.enterContext(patch.dict(os.environ,{"LLM_URL":"","REQUEST_LIMIT":"200","WHATSAPP_ENABLED":"0"}))
        main.init();self.c=TestClient(main.app)
        self.token=self.c.post("/session").json()["token"]
    def chat(self,text):
        r=self.c.post("/whatsapp-demo/message",headers={"Authorization":"Bearer "+self.token},json={"text":text})
        self.assertEqual(r.status_code,200,r.text);return r.json()["reply"]
    def test_demo_end_to_end(self):
        self.assertIn("simulated",self.c.get("/whatsapp-demo").text.lower())
        self.assertIn("Hyderabad",self.chat("city Hyderabad"))
        self.assertIn("options",self.chat("vegetarian under 300 no peanuts"))
        self.assertIn("Added",self.chat("add 1"))
        self.assertIn("Total INR",self.chat("bag"))
        self.assertIn("exact",self.chat("confirm"))
        quote=self.chat("checkout").split("CONFIRM ")[-1]
        self.assertIn("accepted",self.chat("CONFIRM "+quote))
        self.assertIn("Cannot proceed",self.chat("CONFIRM "+quote))
        self.assertIn("Accepted",self.chat("track"))
    def test_disabled_and_signed_webhook(self):
        self.assertEqual(self.c.post("/webhooks/whatsapp",json={}).status_code,503)
        cfg={"WHATSAPP_ENABLED":"1","WHATSAPP_APP_SECRET":"secret","WHATSAPP_VERIFY_TOKEN":"verify","WHATSAPP_ACCESS_TOKEN":"fake","WHATSAPP_PHONE_NUMBER_ID":"123","WHATSAPP_GRAPH_VERSION":"v23.0","WHATSAPP_ALLOWED_SENDERS":"1001"}
        with patch.dict(os.environ,cfg),patch("whatsapp_channel.deliver") as send:
            args={"hub.mode":"subscribe","hub.verify_token":"verify","hub.challenge":"99"}
            self.assertEqual(self.c.get("/webhooks/whatsapp",params=args).text,"99")
            body={"object":"whatsapp_business_account","entry":[{"changes":[{"value":{"metadata":{"phone_number_id":"123"},"messages":[{"from":"1001","id":"msg1","type":"text","text":{"body":"hello"}},{"from":"9999","id":"msg2","type":"text","text":{"body":"hello"}}]}}]}]}
            raw=json.dumps(body).encode();sign="sha256="+hmac.new(b"secret",raw,"sha256").hexdigest()
            self.assertEqual(self.c.post("/webhooks/whatsapp",content=raw).status_code,403)
            self.assertEqual(self.c.post("/webhooks/whatsapp",content=raw,headers={"X-Hub-Signature-256":sign}).json()["processed"],1)
            self.assertEqual(self.c.post("/webhooks/whatsapp",content=raw,headers={"X-Hub-Signature-256":sign}).json()["processed"],0)
            send.assert_called_once()
