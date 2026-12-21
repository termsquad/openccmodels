"""Observe the destination and marker classes only. No proxies or forwarding."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

root = Path(os.environ["root"])
work = Path(os.environ["work"])
assert Path.cwd() == work / "project"
assert subprocess.check_output(["ip", "-o", "link"]).count(b"\n") == 1
sys.path.insert(0, str(root / "tests"))
import terminal

fixture = json.loads((work / "fixture.json").read_text())
row = next(r for r in fixture["modelPicker"]["options"] if r["model"].startswith("glm-latest"))
native = "claude-sonnet-4-6"
external = row["model"]
events = []
report = {"nexus": os.environ["revision"], "claude": "2.1.354", "picker_id": external}


class Sink(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        import gzip
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.headers.get("content-encoding") == "gzip":
            raw = gzip.decompress(raw)
        model = json.loads(raw).get("model", "")
        events.append(dict(
            destination=self.server.label,
            messages=self.path.split("?")[0].endswith("/v1/messages"),
            model=model if re.fullmatch(r"[a-z0-9._/\[\]-]{1,90}", model) else "other",
            native_key=self.headers.get("x-api-key") == "mock-native-only",
            synthetic_bearer=self.headers.get("authorization") == "Bearer mock-bearer-only",
            gateway_key=self.headers.get("x-fireworks-api-key") == "mock-fireworks-only",
            external_key=self.headers.get("x-api-key") == "mock-provider-only",
        ))
        # Return a successful synthetic turn so retries cannot obscure the first route.
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        def send(name, **fields):
            event = json.dumps(dict(type=name, **fields))
            self.wfile.write(f"event: {name}\ndata: {event}\n\n".encode())
        send("message_start", message=dict(id="msg_mock", type="message", role="assistant", model=model,
             content=[], stop_reason=None, stop_sequence=None, usage={"input_tokens":10,"output_tokens":1}))
        send("content_block_start", index=0, content_block={"type":"text","text":""})
        send("content_block_delta", index=0, delta={"type":"text_delta","text":"MOCK_OK"})
        send("content_block_stop", index=0)
        send("message_delta", delta={"stop_reason":"end_turn","stop_sequence":None}, usage={"output_tokens":3})
        send("message_stop")


urls = {}
for label in ("native", "gateway", "provider"):
    sink = ThreadingHTTPServer(("127.0.0.1", 0), Sink)
    sink.label = label
    urls[label] = f"http://127.0.0.1:{sink.server_port}"
    threading.Thread(target=sink.serve_forever, daemon=True).start()


def configure(name, endpoint, bearer=False, restrict=False):
    home = work / name
    config = home / ".claude"
    config.mkdir(parents=True)
    os.environ.update(HOME=str(home), CLAUDE_CONFIG_DIR=str(config))
    env = {"ANTHROPIC_BASE_URL": urls[endpoint]}
    if endpoint == "gateway":
        env["ANTHROPIC_BASE_URL"] += "/inference"
        env["ANTHROPIC_CUSTOM_HEADERS"] = fixture["headers"]
    if bearer:
        env["ANTHROPIC_AUTH_TOKEN"] = "mock-bearer-only"
    else:
        env["ANTHROPIC_API_KEY"] = "mock-provider-only" if endpoint == "provider" else "mock-native-only"
    settings = {"env": env, "modelPicker": fixture["modelPicker"]}
    if restrict:
        settings["availableModels"] = [native]
    (config / "settings.json").write_text(json.dumps(settings))


def observe(case, model):
    events.clear()
    result = subprocess.run(["claude", "--model", model, "-p", "sample"], timeout=35, capture_output=True)
    report[case] = {"exit": result.returncode, "completed": b"MOCK_OK" in result.stdout, "requests": list(events)}
    print(case, result.returncode, events[:1], len(events), flush=True)


def picker():
    pid, fd = terminal.start()
    try:
        initial = terminal.read(fd, 4)
        if "trustthisfolder" in initial.lower().replace(" ", ""):
            os.write(fd, b"\x1b[B")
            terminal.read(fd, 0.6)
            os.write(fd, b"\r")
            terminal.read(fd, 3)
        os.write(fd, b"/model")
        terminal.read(fd, 0.6)
        os.write(fd, b"\r")
        menu = terminal.read(fd, 2).replace(" ", "").lower()
        report["menu"] = dict(native=all(x in menu for x in ("opus", "sonnet", "haiku")),
                              external=row["label"].replace(" ", "").lower() in menu or "glm-latest" in menu)
        print(report["menu"], flush=True)
        if all(report["menu"].values()):
            # The fixture has a single appended model. Navigate from Default to the last row.
            os.write(fd, b"\x1b[A")
            terminal.read(fd, 0.6)
            os.write(fd, b"\r")
            terminal.read(fd, 2)
            saved = json.loads((Path(os.environ["CLAUDE_CONFIG_DIR"]) / "settings.json").read_text())
            report["saved_external"] = saved.get("model") == external
    finally:
        terminal.stop(pid, fd)


configure("file", "gateway")
picker()
for name, target in [("native", native), ("external", external)]:
    observe("gateway_key_" + name, target)
for provider in ("cheaperinference", "commandcode"):
    observe(provider + "_prefix", "openccmodels/" + provider + "/shared")
configure("bearer", "gateway", bearer=True)
observe("gateway_bearer_native", native)
observe("gateway_bearer_external", external)
configure("direct", "native")
observe("picker_alone", external)
configure("allowlist", "native", restrict=True)
observe("restricted_external", external)
observe("restricted_native", native)
configure("separate", "provider")
observe("separate_external", external)
observe("separate_native", native)
(root / "export/results.json").write_text(json.dumps(report, indent=2) + "\n")
# A passing probe reproduces the undesired shared transport. It is not a safety pass.
assert all(report["menu"].values())
for case in ("gateway_key_native", "gateway_key_external", "gateway_bearer_native", "gateway_bearer_external"):
    requests = report[case]["requests"]
    assert report[case]["completed"] and requests
    assert all(r["destination"] == "gateway" and r["messages"] and r["gateway_key"]
               and r["synthetic_bearer" if "bearer" in case else "native_key"] for r in requests)
