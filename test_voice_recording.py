import unittest,os
from unittest.mock import patch,AsyncMock,MagicMock
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi.testclient import TestClient
import main
class VoiceRecordingTest(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(main,"DB",Path(tmp)/"demo.sqlite"))
        self.enterContext(patch.object(main,"voice_quota",[]))
        self.enterContext(patch.dict(os.environ,{"GROQ_API_KEY":"dummy-test-key","REQUEST_LIMIT":"200"}))
        main.init()
        self.client=self.enterContext(TestClient(main.app))
        self.client.headers["Authorization"]="Bearer "+self.client.post("/session").json()["token"]
    def test_only_explicit_upload_and_quota(self):
        fake=b"RIFF"+b"\x00"*500
        headers={"Content-Type":"audio/wav"}
        self.assertEqual(self.client.post("/voice/transcribe",content=fake,headers=headers).status_code,400)
        headers["X-Voice-Consent"]="yes"
        self.assertEqual(self.client.post("/voice/transcribe",content=b"a"*400001,headers=headers).status_code,413)
        with patch("httpx.AsyncClient") as cls:
            response=MagicMock(status_code=200);response.json.return_value={"text":"spicy biryani under 300"}
            cls.return_value.__aenter__.return_value.post=AsyncMock(return_value=response)
            for _ in range(4):
                r=self.client.post("/voice/transcribe",content=fake,headers=headers)
                self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(r.json()["text"],"spicy biryani under 300")
            self.assertEqual(cls.return_value.__aenter__.return_value.post.call_args.kwargs["data"]["language"],"en")
            self.assertEqual(self.client.post("/voice/transcribe",content=fake,headers=headers).status_code,429)
