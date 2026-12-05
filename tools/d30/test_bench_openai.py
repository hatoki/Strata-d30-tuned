"""Tests for tools/d30/bench_openai.py against a fake streaming OpenAI server (no GPU, no network)."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_openai  # noqa: E402

GAP = 0.05


class FakeServer:
    def __init__(self, chunks=10, prompt_tokens=1000, usage=True, reasoning=0):
        self.chunks, self.prompt_tokens, self.usage, self.reasoning = chunks, prompt_tokens, usage, reasoning
        self.seen = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.seen.append({"auth": self.headers.get("Authorization"), "body": body})
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for i in range(outer.chunks):
                    time.sleep(GAP)
                    field = "reasoning_content" if i < outer.reasoning else "content"
                    d = {"choices": [{"index": 0, "delta": {field: f"w{i} "}}]}
                    self.wfile.write(f"data: {json.dumps(d)}\n\n".encode())
                    self.wfile.flush()
                if outer.usage:
                    u = {"choices": [], "usage": {"prompt_tokens": outer.prompt_tokens,
                                                  "completion_tokens": outer.chunks}}
                    self.wfile.write(f"data: {json.dumps(u)}\n\n".encode())
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


class BenchTests(unittest.TestCase):
    def test_measure_uses_usage_chunk(self):
        s = FakeServer(chunks=10, prompt_tokens=1000)
        try:
            r = bench_openai.measure(s.url, "m", "hello", 256)
        finally:
            s.close()
        self.assertEqual(r.completion_tokens, 10)
        self.assertEqual(r.prompt_tokens, 1000)
        self.assertTrue(r.exact)
        expected = 1 / GAP  # 9 tokens over 9 gaps
        self.assertLess(abs(r.decode_tps - expected) / expected, 0.15, r.decode_tps)
        self.assertGreater(r.prompt_tps, 0)
        self.assertEqual(s.seen[0]["body"]["temperature"], 0)
        self.assertTrue(s.seen[0]["body"]["stream"])

    def test_measure_without_usage_counts_chunks(self):
        s = FakeServer(chunks=7, usage=False)
        try:
            r = bench_openai.measure(s.url, "m", "x" * 400, 256)
        finally:
            s.close()
        self.assertEqual(r.completion_tokens, 7)
        self.assertEqual(r.prompt_tokens, 100)
        self.assertFalse(r.exact)

    def test_sends_bearer_key(self):
        s = FakeServer(chunks=3)
        try:
            bench_openai.measure(s.url, "m", "hi", 16, api_key="k1")
        finally:
            s.close()
        self.assertEqual(s.seen[0]["auth"], "Bearer k1")

    def test_request_disables_prompt_cache_and_adds_nonce(self):
        s = FakeServer(chunks=3)
        try:
            bench_openai.measure(s.url, "m", "the prompt", 16, nonce="run-7")
        finally:
            s.close()
        body = s.seen[0]["body"]
        self.assertIs(body["cache_prompt"], False)
        content = body["messages"][0]["content"]
        self.assertTrue(content.startswith("run-7"), content)
        self.assertIn("the prompt", content)

    def test_reasoning_tokens_count_for_timing(self):
        s = FakeServer(chunks=10, reasoning=4)
        try:
            r = bench_openai.measure(s.url, "m", "hello", 256)
        finally:
            s.close()
        self.assertTrue(r.thought)
        expected = 1 / GAP  # timing starts at the first reasoning token: 9 tokens over 9 gaps
        self.assertLess(abs(r.decode_tps - expected) / expected, 0.15, r.decode_tps)

    def test_only_reasoning_is_not_an_error(self):
        s = FakeServer(chunks=5, reasoning=5)
        try:
            r = bench_openai.measure(s.url, "m", "hello", 256)
        finally:
            s.close()
        self.assertTrue(r.thought)
        self.assertEqual(r.completion_tokens, 5)

    def test_append_row_median(self):
        R = bench_openai.Result
        rs = [R(100, 10, 1.0, 100.0, 5.0, "", True), R(100, 10, 1.0, 300.0, 7.0, "", True),
              R(100, 10, 1.0, 200.0, 6.0, "", True)]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "RESULTS.md")
            bench_openai.append_row(p, "my label", rs, rs, engine="abc123")
            rows = [l for l in open(p).read().splitlines() if "my label" in l]
        self.assertEqual(len(rows), 1)
        cells = [c.strip() for c in rows[0].strip("|").split("|")]
        self.assertEqual(cells[1], "my label")
        self.assertEqual(cells[2], "abc123")
        self.assertEqual(cells[3], "6.0")    # SHORT decode median
        self.assertEqual(cells[4], "200")    # LONG prompt median


if __name__ == "__main__":
    unittest.main()
