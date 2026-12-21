"""Synthetic, loopback-only Messages endpoints. Retain classifications, never headers or prompts."""
import os
import gzip
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXTERNAL = "openccmodels/mock/test"
events = []
mode = "text"
stream_started = threading.Event()
stream_closed = threading.Event()

class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        events.append({"server": self.server.name, "kind": "get"})
        self.send_error(404)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.headers.get("content-encoding") == "gzip":
            body = gzip.decompress(body)
        try:
            request = json.loads(body)
        except ValueError:
            request = {}
        model = request.get("model", "")
        path = self.path.split("?")[0]
        kind = {"/v1/messages": "messages", "/v1/messages/count_tokens": "count"}.get(path, "other")
        auth = self.headers.get("x-api-key")
        key = {"mock-native-only": "native", "mock-external-only": "external"}.get(auth, "unknown")
        last = request.get("messages", [{}])[-1].get("content", "")
        record = dict(server=self.server.name, kind=kind, key=key, bearer="authorization" in self.headers,
                      model=model if model in [EXTERNAL, "test"] or model.startswith("claude-") else "other",
                      stream=request.get("stream", False), result="tool_result" in str(last))
        record["wrong_marker"] = (b"mock-native-only" if self.server.name == "B" else b"mock-external-only") in (str(self.headers).encode() + body)
        record["fixture_read"] = "synthetic tool output" in str(last)
        events.append(record)
        if kind == "count":
            return self.reply(200, {"input_tokens": 10})
        if kind != "messages":
            return self.reply(404, {})
        if mode == "error":
            return self.reply(400, {"type": "error", "error": {"type": "invalid_request_error", "message": "Synthetic refusal"}})
        if mode == "redirect" and self.server.name == "B":
            self.send_response(307)
            self.send_header("Location", "http://127.0.0.1:18381/redirected")
            self.end_headers()
            return
        tool = mode == "tool" and not record["result"]
        block = ({"type":"tool_use","id":"toolu_fixture","name":"Read","input":{"file_path":os.path.abspath("spike-fixture.txt")}}
                 if tool else {"type":"text","text":"MOCK_OK"})
        reason = "tool_use" if tool else "end_turn"
        msg = dict(id="msg_fixture", type="message", role="assistant", model=model, content=[], stop_reason=None,
                   stop_sequence=None, usage={"input_tokens":10,"output_tokens":1})
        if not record["stream"]:
            return self.reply(200, dict(msg, content=[block], stop_reason=reason))
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        def send(name, **fields):
            data = json.dumps(dict(type=name, **fields))
            self.wfile.write(f"event: {name}\ndata: {data}\n\n".encode())
            self.wfile.flush()
        send("message_start", message=msg)
        send("content_block_start", index=0, content_block=dict(block, input={}) if tool else dict(block, text=""))
        delta = (dict(type="input_json_delta", partial_json=json.dumps(block["input"]))
                 if tool else dict(type="text_delta", text="MOCK_OK"))
        send("content_block_delta", index=0, delta=delta)
        if mode == "cancel":
            stream_started.set()
            self.connection.settimeout(12)
            try:
                if not self.connection.recv(1):
                    stream_closed.set()
            except ConnectionResetError:
                stream_closed.set()
            except TimeoutError:
                pass
            return
        send("content_block_stop", index=0)
        send("message_delta", delta=dict(stop_reason=reason, stop_sequence=None), usage={"output_tokens":5})
        send("message_stop")

    def reply(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

def listen():
    for name, port in [("A",18381),("B",18382)]:
        server = ThreadingHTTPServer(("127.0.0.1", port), Endpoint)
        server.name = name
        threading.Thread(target=server.serve_forever, daemon=True).start()
