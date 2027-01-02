"""A scripted OpenAI-compatible server for tests and measurements.

    with MockOpenAI([{"content": "hi", "tool_calls": []}]) as mock:
        ...  # mock.base_url, mock.requests, mock.auth

A reply is {"content", "tool_calls": [{"name", "arguments"}], "reasoning", "status",
"body", "side_effect", "raw", "cut"}: "reasoning" is returned as reasoning_content;
"raw" sends that body verbatim (JSON, or one SSE data line when the request asks
for a stream); "cut" ends the response early.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _chunks(message, usage):
    if message.get("reasoning_content"):
        text = message["reasoning_content"]
        half = len(text) // 2
        for part in (text[:half], text[half:]):
            yield {"choices": [{"index": 0, "delta": {"reasoning_content": part}, "finish_reason": None}]}
    if message.get("content"):
        yield {"choices": [{"index": 0, "delta": {"role": "assistant", "content": message["content"]}, "finish_reason": None}]}
    for i, call in enumerate(message.get("tool_calls") or []):
        args = call["function"]["arguments"]
        half = len(args) // 2
        first = {"index": i, "id": call["id"], "type": "function", "function": {"name": call["function"]["name"], "arguments": args[:half]}}
        second = {"index": i, "function": {"arguments": args[half:]}}
        yield {"choices": [{"index": 0, "delta": {"tool_calls": [first]}, "finish_reason": None}]}
        yield {"choices": [{"index": 0, "delta": {"tool_calls": [second]}, "finish_reason": None}]}
    reason = "tool_calls" if message.get("tool_calls") else "stop"
    yield {"choices": [{"index": 0, "delta": {}, "finish_reason": reason}], "usage": usage}


class MockOpenAI:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []
        self.auth = []
        self.time_in_handler = 0.0
        self.first_request_at = None
        self._lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _send(self, status, body):
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _stream(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()

            def do_GET(self):
                if self.path.endswith("/models"):
                    self._send(200, json.dumps({"object": "list", "data": [{"id": "mock", "object": "model"}]}).encode())
                else:
                    self._send(404, b"{}")

            def do_POST(self):
                t0 = time.perf_counter()
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                with outer._lock:
                    outer.requests.append(body)
                    outer.auth.append(self.headers.get("Authorization"))
                    if outer.first_request_at is None:
                        outer.first_request_at = time.perf_counter()
                    reply = outer.replies.pop(0) if outer.replies else {"content": "done", "tool_calls": []}
                    n = len(outer.requests)
                if reply.get("side_effect"):
                    reply["side_effect"](body)
                if reply.get("status", 200) != 200:
                    self._send(reply["status"], json.dumps({"error": {"message": reply.get("body", "boom")}}).encode())
                    outer.time_in_handler += time.perf_counter() - t0
                    return
                if "raw" in reply:
                    raw = reply["raw"].encode()
                    if body.get("stream"):
                        self._stream()
                        self.wfile.write(b"data: " + raw + b"\n\n")
                        self.wfile.flush()
                        self.close_connection = True
                    else:
                        self._send(200, raw)
                    outer.time_in_handler += time.perf_counter() - t0
                    return
                calls = [
                    {"id": f"call_{n}_{i}", "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c.get("arguments") or {})}}
                    for i, c in enumerate(reply.get("tool_calls") or [])
                ]
                message = {"role": "assistant", "content": reply.get("content"), "tool_calls": calls or None}
                if reply.get("reasoning"):
                    message["reasoning_content"] = reply["reasoning"]
                usage = {"prompt_tokens": reply.get("input", 100), "completion_tokens": reply.get("output", 10), "prompt_tokens_details": {"cached_tokens": 0}}
                if body.get("stream"):
                    self._stream()
                    chunks = list(_chunks(message, usage))
                    for chunk in chunks[:1] if reply.get("cut") else chunks:
                        self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
                        self.wfile.flush()
                    if not reply.get("cut"):
                        self.wfile.write(b"data: [DONE]\n\n")
                        self.wfile.flush()
                    self.close_connection = True
                else:
                    data = json.dumps({"id": "x", "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": "stop"}], "usage": usage}).encode()
                    if reply.get("cut"):
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(data) * 2))
                        self.end_headers()
                        self.wfile.write(data[: len(data) // 2])
                        self.wfile.flush()
                        self.close_connection = True
                    else:
                        self._send(200, data)
                outer.time_in_handler += time.perf_counter() - t0

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self):
        host, port = self._server.server_address
        return f"http://{host}:{port}/v1"

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)
