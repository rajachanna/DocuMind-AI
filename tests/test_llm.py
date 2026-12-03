import json
import unittest
from unittest.mock import patch

from documind import llm

class FakeResponse:
    def __init__(self,payload):self.payload=payload
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,limit=-1):return json.dumps(self.payload).encode()

class LLMTests(unittest.TestCase):
    def test_provider_is_disabled_without_all_settings(self):
        with patch.multiple(llm,LLM_BASE_URL="",LLM_API_KEY="secret",LLM_MODEL=""):
            self.assertFalse(llm.configured())
            self.assertIsNone(llm.generate_answer("Question?",[]))
    def test_provider_receives_context_and_returns_answer(self):
        payload={"choices":[{"message":{"content":"The pilot budget is USD 185,000 [1]."}}]}
        source=[{"filename":"brief.txt","locator":"Page 2","content":"The proposed pilot budget is USD 185,000."}]
        with patch.multiple(llm,LLM_BASE_URL="https://provider.example/v1",
                            LLM_API_KEY="private-test-key",LLM_MODEL="test-model"), \
             patch("documind.llm.urllib.request.urlopen",return_value=FakeResponse(payload)) as request:
            self.assertTrue(llm.configured())
            answer=llm.generate_answer("What is the budget?",source)
        self.assertIn("185,000",answer)
        req=request.call_args.args[0]
        self.assertEqual(req.full_url,"https://provider.example/v1/chat/completions")
        self.assertEqual(req.get_header("Authorization"),"Bearer private-test-key")
        body=json.loads(req.data)
        self.assertIn("brief.txt",body["messages"][1]["content"])
        self.assertIn("[1]",body["messages"][1]["content"])
    def test_insecure_remote_endpoint_is_rejected(self):
        with patch.multiple(llm,LLM_BASE_URL="http://provider.example/v1",
                            LLM_API_KEY="secret",LLM_MODEL="test"):
            with self.assertRaises(RuntimeError):llm.generate_answer("Question?",[])
    def test_empty_provider_answer_is_rejected(self):
        payload={"choices":[{"message":{"content":"  "}}]}
        with patch.multiple(llm,LLM_BASE_URL="https://provider.example/v1",
                            LLM_API_KEY="secret",LLM_MODEL="test"), \
             patch("documind.llm.urllib.request.urlopen",return_value=FakeResponse(payload)):
            with self.assertRaises(RuntimeError):llm.generate_answer("Question?",[])

if __name__=="__main__":unittest.main(verbosity=2)
