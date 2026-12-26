import os, unittest, json
from unittest.mock import patch, MagicMock
import httpx
from planner import model_plan

class HostedPlanner(unittest.TestCase):
    def test_groq_transport_and_validated_plan(self):
        with patch.dict(os.environ,{"LLM_PROVIDER":"groq","GROQ_API_KEY":"test-key","LLM_MODEL":"qwen/qwen3.8-27b","LLM_URL":"http://example.invalid"},clear=True):
            with patch("planner.httpx.Client") as factory:
                client=factory.return_value.__enter__.return_value
                client.post.return_value.raise_for_status.return_value.json.return_value={"choices":[{"message":{"content":json.dumps({"action":"search","query":"dosa"})}}]}
                self.assertEqual(model_plan("I want dosa",{}).query,"dosa")
                args,kwargs=client.post.call_args
                self.assertEqual(args[0],"https://api.groq.com/openai/v1/chat/completions")
                self.assertEqual(kwargs["headers"]["Authorization"],"Bearer test-key")
                self.assertEqual(kwargs["json"]["reasoning_effort"],"none")
                self.assertEqual(kwargs["json"]["response_format"],{"type":"json_object"})
                client.post.return_value.raise_for_status.return_value.json.return_value={"choices":[{"message":{"content":'{"action":"confirm_order"}'}}]}
                self.assertIsNone(model_plan("order",{}))
                client.post.side_effect=httpx.ConnectError("offline")
                self.assertIsNone(model_plan("dosa",{}))
    def test_missing_key_no_network(self):
        with patch.dict(os.environ,{"LLM_PROVIDER":"groq"},clear=True),patch("planner.httpx.Client") as factory:
            self.assertIsNone(model_plan("dosa",{}))
            factory.assert_not_called()
    def test_local_default(self):
        with patch.dict(os.environ,{},clear=True),patch("planner.httpx.Client") as factory:
            client=factory.return_value.__enter__.return_value
            client.post.return_value.raise_for_status.return_value.json.return_value={"choices":[{"message":{"content":'{"action":"search","query":"dosa"}'}}]}
            self.assertEqual(model_plan("dosa",{}).query,"dosa")
            self.assertEqual(client.post.call_args.args[0],"http://127.0.0.1:11434/v1/chat/completions")

if __name__=="__main__": unittest.main()
