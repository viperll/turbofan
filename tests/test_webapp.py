from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from aviation_engine_agent.config import AgentSettings, AuthSettings, MemorySettings, ReferenceSettings
from aviation_engine_agent.models import KnowledgeChunk
from aviation_engine_agent.webapp import create_app


class WebAppTests(unittest.TestCase):
    def test_home_page_renders(self) -> None:
        app = create_app()
        client = TestClient(app)
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("ENGINEERING KNOWLEDGE CONSOLE", response.text)
        self.assertIn("conversation-id-input", response.text)
        self.assertIn("external-toggle", response.text)
        self.assertIn("memory-turn-count", response.text)
        self.assertIn("reference-doc-count", response.text)
        self.assertIn("source-policy-box", response.text)
        self.assertIn("login-form", response.text)
        self.assertIn("register-form", response.text)

    def test_ask_endpoint_returns_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            chunk_dir = base / "chunks"
            chunk_dir.mkdir(parents=True, exist_ok=True)
            chunk = KnowledgeChunk(
                chunk_id="demo",
                source_path="demo.pdf",
                source_title="航空发动机设计手册 第8册 压气机",
                page_start=30,
                page_end=30,
                extraction_method="ocr",
                text="压气机喘振分析需要检查工作线、喘振线、压比、流量以及稳定裕度，并结合试验或CFD验证。",
                char_count=48,
                metadata={
                    "volume_label": "第8册",
                    "topic": "压气机",
                    "subsystem_tags": ["压气机"],
                    "page_role": "content",
                },
            )
            with (chunk_dir / "demo.jsonl").open("w", encoding="utf-8") as handle:
                handle.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n")
            manifest = {
                "pdf_root": "demo",
                "files": [
                    {
                        "pdf_name": "compressor.pdf",
                        "status": "indexed",
                        "pages_processed": 1,
                        "chunk_count": 1,
                        "chunk_file": str(chunk_dir / "demo.jsonl"),
                    }
                ],
                "total_pages_processed": 1,
                "total_chunks": 1,
            }
            (base / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            settings = AgentSettings(
                index_dir=base,
                memory=MemorySettings(memory_dir=base / "memory"),
                references=ReferenceSettings(reference_library_dir=base / "references"),
                auth=AuthSettings(enabled=False),
            )
            app = create_app(settings)
            client = TestClient(app)
            response = client.post(
                "/api/ask",
                json={
                    "question": "压气机喘振怎么分析",
                    "conversation_summary": "",
                    "conversation_id": "conv-web-1",
                    "enable_memory": True,
                    "enable_external_references": False,
                    "enable_engineering_priors": True,
                },
            )
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["conversation_id"], "conv-web-1")
            self.assertIn("required_inputs", payload["normalized_question"])
            self.assertIn("analysis_dimensions", payload["normalized_question"])
            self.assertIn("source_summary", payload["context_envelope"])
            self.assertEqual(len(payload["evidence"]), 1)

    def test_status_endpoint_exposes_memory_and_reference_library(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            references_dir = base / "references"
            references_dir.mkdir(parents=True, exist_ok=True)
            (references_dir / "sample.jsonl").write_text(
                json.dumps(
                    {
                        "title": "Reference A",
                        "text": "compressor surge margin and transient stall margin engineering note",
                        "url": "https://example.com/ref-a",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            settings = AgentSettings(
                index_dir=base / "index",
                memory=MemorySettings(memory_dir=base / "memory"),
                references=ReferenceSettings(reference_library_dir=references_dir),
                auth=AuthSettings(enabled=False),
            )
            app = create_app(settings)
            client = TestClient(app)
            response = client.get("/api/status")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertIn("memory", payload)
            self.assertIn("reference_library", payload)
            self.assertTrue(payload["reference_library"]["enabled"])
            self.assertEqual(payload["reference_library"]["file_count"], 1)
            self.assertIn("remote_references", payload)

    def test_ask_endpoint_returns_json_detail_on_unexpected_error(self) -> None:
        app = create_app(AgentSettings(auth=AuthSettings(enabled=False)))
        app.state.agent.ask = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("boom"))
        client = TestClient(app)
        response = client.post("/api/ask", json={"question": "测试问题", "conversation_summary": ""})
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["detail"], "RuntimeError: boom")

    def test_protected_api_requires_login(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            settings = AgentSettings(
                pdf_root=base / "pdfs",
                index_dir=base / "index",
                memory=MemorySettings(memory_dir=base / "memory"),
                references=ReferenceSettings(reference_library_dir=base / "references"),
                auth=AuthSettings(
                    enabled=True,
                    allow_registration=True,
                    users_path=base / "auth" / "users.json",
                    sessions_path=base / "auth" / "sessions.json",
                ),
            )
            settings.pdf_root.mkdir(parents=True, exist_ok=True)
            app = create_app(settings)
            client = TestClient(app)
            response = client.get("/api/status")
            self.assertEqual(response.status_code, 401)

    def test_register_login_and_logout_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            settings = AgentSettings(
                pdf_root=base / "pdfs",
                index_dir=base / "index",
                memory=MemorySettings(memory_dir=base / "memory"),
                references=ReferenceSettings(reference_library_dir=base / "references"),
                auth=AuthSettings(
                    enabled=True,
                    allow_registration=True,
                    users_path=base / "auth" / "users.json",
                    sessions_path=base / "auth" / "sessions.json",
                ),
            )
            settings.pdf_root.mkdir(parents=True, exist_ok=True)
            app = create_app(settings)
            client = TestClient(app)

            register_response = client.post(
                "/api/auth/register",
                json={
                    "username": "engine_user",
                    "password": "StrongPass123",
                    "confirm_password": "StrongPass123",
                },
            )
            self.assertEqual(register_response.status_code, 200)
            self.assertTrue(register_response.json()["authenticated"])
            self.assertEqual(register_response.json()["username"], "engine_user")

            status_response = client.get("/api/status")
            self.assertEqual(status_response.status_code, 200)

            logout_response = client.post("/api/auth/logout", json={})
            self.assertEqual(logout_response.status_code, 200)
            self.assertFalse(logout_response.json()["authenticated"])

            status_after_logout = client.get("/api/status")
            self.assertEqual(status_after_logout.status_code, 401)

            login_response = client.post(
                "/api/auth/login",
                json={"username": "engine_user", "password": "StrongPass123"},
            )
            self.assertEqual(login_response.status_code, 200)
            self.assertTrue(login_response.json()["authenticated"])

            status_after_login = client.get("/api/status")
            self.assertEqual(status_after_login.status_code, 200)


if __name__ == "__main__":
    unittest.main()
