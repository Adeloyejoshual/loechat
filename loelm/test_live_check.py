"""Unit tests for the Python LoeLM live-check client; uses a local mock server."""
from __future__ import annotations

import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from loelm.live_check import run_live_check


class LiveCheckClientTests(unittest.TestCase):
    def test_queries_health_then_generation_and_returns_checkpoint_diagnostics(self):
        captured: dict = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "success": True,
                    "status": "ready",
                    "experiment_label": "TEST-ONLY",
                    "checkpoint": "test.pt",
                    "checkpoint_sha256": "a" * 64,
                    "max_sequence_length": 128,
                }).encode())

            def do_POST(self):
                captured["api_key"] = self.headers.get("X-LoeLM-API-Key")
                captured["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "success": True,
                    "model": "LoeLM",
                    "experiment_label": "TEST-ONLY",
                    "checkpoint_sha256": "a" * 64,
                    "generated_tokens": 2,
                    "text": "A test reply.",
                    "diagnostics": {"signals": ["generation-ended-at-token-limit-without-eos"]},
                }).encode())

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with patch.dict(os.environ, {
                "AI_MODEL_URL": f"http://127.0.0.1:{server.server_address[1]}",
                "AI_MODEL_API_KEY": "k" * 40,
                "AI_MODEL_MAX_NEW_TOKENS": "7",
                "AI_MODEL_TEMPERATURE": "0.2",
                "AI_MODEL_TOP_K": "3",
            }):
                secret_prompt = "PRIVATE prompt text"
                report = run_live_check(secret_prompt)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(captured["api_key"], "k" * 40)
        self.assertEqual(captured["body"]["prompt"], secret_prompt)
        self.assertEqual(captured["body"]["max_new_tokens"], 7)
        self.assertEqual(report["service"]["checkpoint_sha256"], "a" * 64)
        self.assertEqual(report["generation"]["text"], "A test reply.")
        self.assertNotIn(secret_prompt, json.dumps(report))

    def test_requires_configured_internal_service_and_api_key(self):
        with patch.dict(os.environ, {"AI_MODEL_URL": "", "AI_MODEL_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "AI_MODEL_URL"):
                run_live_check("A")


if __name__ == "__main__":
    unittest.main()
