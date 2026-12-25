import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app import main, config, rag, models
from app.documents import extract, chunk_sections
from app.store import Store

class AppTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.tmp.name)/"test.sqlite")
        self.patcher=patch.object(main,"store",self.store)
        self.patcher.start()
        self.client=TestClient(main.app)
    def tearDown(self):
        self.client.close()
        self.patcher.stop()
        self.tmp.cleanup()
    def seed(self):
        self.store.add("one","policy.txt","hash1",config.EMBED_MODEL,
                       [{"location":"Document","text":"Travel allowance SAR 500."}],[[1,0]])
    def test_upload_and_delete(self):
        with patch.object(models,"embed",AsyncMock(return_value=[[1,0]])):
            response=self.client.post("/api/documents",files={"file":("policy.txt",b"Travel SAR 500.","text/plain")})
        self.assertEqual(response.status_code,201,response.text)
        doc_id=response.json()["id"]
        self.assertEqual(len(self.client.get("/api/documents").json()),1)
        self.assertEqual(self.client.delete("/api/documents/"+doc_id).status_code,200)
        self.assertEqual(self.store.list(),[])
        self.assertEqual(self.client.delete("/api/documents/"+doc_id).status_code,404)
    def test_question_local(self):
        self.seed()
        with patch.object(models,"embed",AsyncMock(return_value=[[1,0]])), patch.object(models,"generate",AsyncMock(return_value="SAR 500 [1].")):
            r=self.client.post("/api/ask",json={"question":"Travel limit?"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["provider"],"ollama")
        self.assertEqual(r.json()["sources"][0]["name"],"policy.txt")
    def test_cloud_requires_consent(self):
        r=self.client.post("/api/ask",json={"question":"Travel?","provider":"openrouter"})
        self.assertEqual(r.status_code,400)
    def test_auto_fallback(self):
        self.seed()
        with patch.object(models,"embed",AsyncMock(return_value=[[1,0]])), patch.object(models,"generate",AsyncMock(side_effect=[models.ProviderError("offline"),"SAR 500 [1]"])) as generate:
            r=self.client.post("/api/ask",json={"question":"Travel?","provider":"auto","allow_cloud":True})
        self.assertEqual(r.json()["provider"],"openrouter")
        self.assertEqual([x.args[1] for x in generate.call_args_list],["ollama","openrouter"])
    def test_empty_library(self):
        r=self.client.post("/api/ask",json={"question":"Test?"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["sources"],[])
    def test_bad_file(self):
        r=self.client.post("/api/documents",files={"file":("bad.exe",b"bad","application/octet-stream")})
        self.assertEqual(r.status_code,400)
    def test_duplicate(self):
        with patch.object(models,"embed",AsyncMock(return_value=[[1,0]])):
            for expected in (201,409):
                r=self.client.post("/api/documents",files={"file":("a.txt",b"duplicate","text/plain")})
                self.assertEqual(r.status_code,expected)
    def test_cross_origin(self):
        r=self.client.post("/api/ask",json={"question":"Test?"},headers={"Origin":"https://example.com"})
        self.assertEqual(r.status_code,403)
    def test_ui(self):
        self.assertIn("Ask your documents",self.client.get("/").text)
        self.assertEqual(self.client.get("/assets/app.js").status_code,200)

class RetrievalTests(unittest.TestCase):
    def test_chunking_arabic(self):
        text="مرحبا بالعالم. " * 200
        chunks=chunk_sections(extract("demo.txt",text.encode("utf-8")))
        self.assertGreater(len(chunks),1)
        self.assertTrue(all(len(c["text"])<=1000 for c in chunks))
    def test_cosine_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/"test.db")
            for id,v in (("near",[1,0]),("far",[0,1])):
                store.add(id,id,id,"test",[{"location":"Page 1","text":id}],[v])
            self.assertEqual(store.search([1,0],"test")[0]["id"],"near")
            self.assertEqual(store.search([1,0],"test",["far"])[0]["id"],"far")
            self.assertEqual(store.search([1,0],"other"),[])
if __name__=="__main__":
    unittest.main()
