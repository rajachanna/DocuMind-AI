import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
import documind.api as api
from documind.database import Database
from documind.service import DocuMindService

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        api.db=Database(Path(self.temp.name)/"api.sqlite3")
        api.service=DocuMindService(api.db)
        self.client=TestClient(api.app)
        self.brief=b"""Northstar Studio sample brief.
        Proposed launch budget USD 185,000.
        Pilot storefront launch date is 8 February 2027.
        Contact finance@example.test.
        """
        self.notes=b"""Northstar Studio leadership notes.
        Finance review deadline is 8 January 2027.
        The launch budget is USD 185,000.
        """
    def tearDown(self):
        self.client.close()
        self.temp.cleanup()
    def upload(self,name,content):
        return self.client.post("/api/upload",files={"file":(name,content,"text/plain")})
    def test_static_and_health_routes(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/styles.css").status_code,200)
        self.assertEqual(self.client.get("/app.js").status_code,200)
        health=self.client.get("/api/health")
        self.assertEqual(health.status_code,200)
        self.assertEqual(health.json()["name"],"DocuMind AI")
        self.assertFalse(health.json()["llm_configured"])
    def test_upload_duplicate_list_and_detail(self):
        response=self.upload("brief.txt",self.brief)
        self.assertEqual(response.status_code,200,response.text)
        doc=response.json()["document"]
        self.assertGreater(doc["chunk_count"],0)
        duplicate=self.upload("renamed.txt",self.brief)
        self.assertEqual(duplicate.status_code,409)
        listing=self.client.get("/api/documents").json()
        self.assertEqual(listing["total"],1)
        detail=self.client.get("/api/documents/"+doc["id"])
        self.assertIn("185,000",detail.json()["document"]["preview"])
    def test_search_ask_summary_and_extract(self):
        doc=self.upload("brief.txt",self.brief).json()["document"]
        search=self.client.post("/api/search",json={"query":"launch budget"})
        self.assertEqual(search.status_code,200)
        self.assertIn("185,000",search.json()["results"][0]["snippet"])
        answer=self.client.post("/api/ask",json={"question":"What is the launch budget?"})
        self.assertEqual(answer.status_code,200)
        self.assertIn("185,000",answer.json()["answer"])
        self.assertEqual(answer.json()["mode"],"retrieval-only")
        summary=self.client.post("/api/summarize",json={"document_id":doc["id"]})
        self.assertEqual(summary.status_code,200)
        extracted=self.client.post("/api/extract",json={"document_id":doc["id"]})
        self.assertIn("finance@example.test",extracted.json()["fields"]["emails"])
    def test_compare_and_delete(self):
        a=self.upload("brief.txt",self.brief).json()["document"]
        b=self.upload("notes.txt",self.notes).json()["document"]
        compare=self.client.post("/api/compare",json={"document_ids":[a["id"],b["id"]]})
        self.assertEqual(compare.status_code,200)
        self.assertEqual(len(compare.json()["documents"]),2)
        deleted=self.client.delete("/api/documents/"+a["id"])
        self.assertEqual(deleted.status_code,200)
        self.assertEqual(self.client.get("/api/documents").json()["total"],1)
        self.assertEqual(self.client.delete("/api/documents/"+a["id"]).status_code,404)
    def test_reject_unsupported_and_invalid_payload(self):
        bad=self.upload("script.exe",b"not an allowed document")
        self.assertEqual(bad.status_code,422)
        short=self.client.post("/api/search",json={"query":"x"})
        self.assertEqual(short.status_code,422)
        compare=self.client.post("/api/compare",json={"document_ids":["one"]})
        self.assertEqual(compare.status_code,422)

if __name__=="__main__":unittest.main(verbosity=2)
