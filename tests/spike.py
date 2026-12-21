"""Observe the installed CLI, with real HTTP on two isolated loopback ports."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import signal
import mock_server as mock
import terminal

WORK = Path(os.environ["work"])
ROOT = Path(os.environ["root"])
PLUGIN = WORK / "spike"
REPORT = ROOT / "export" / "results.json"
results = {}


def record(name, passed, **details):
    results[name] = dict(status="PASS" if passed else "FAIL", **details)
    print(name, results[name]["status"], flush=True)
    REPORT.write_text(json.dumps(results, indent=2) + "\n")


def isolated_home(name):
    home = WORK / name
    config = home / ".claude"
    config.mkdir(parents=True)
    os.environ.update(HOME=str(home), CLAUDE_CONFIG_DIR=str(config))
    return config


def plugin_args(fault):
    if fault == "absent":
        return []
    if fault == "none":
        return ["--plugin-dir", str(PLUGIN)]
    variant = WORK / ("mod-" + fault)
    shutil.copytree(PLUGIN, variant, ignore=shutil.ignore_patterns("types"))
    source = variant / "hooks/register.ts"
    code = source.read_text()
    if fault == "broken":
        code = "export function register() { throw new Error('Synthetic load failure') }"
    else:
        assert 'fault: string = "none"' in code
        code = code.replace('fault: string = "none"', f'fault: string = "{fault}"')
    source.write_text(code)
    return ["--plugin-dir", str(variant)]


def run_case(name, model=mock.EXTERNAL, fault="none", mode="text", expect="blocked"):
    config = isolated_home("home-" + name)
    args = plugin_args(fault)
    if model is None:
        (config / "settings.json").write_text(json.dumps({"model": mock.EXTERNAL}))
    else:
        args += ["--model", model]
    mock.events.clear()
    mock.mode = mode
    prompt = "/spike-check" if name == "command" else "Read the sample file."
    cmd = ["claude", *args, "-p", prompt]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=70)
    except subprocess.TimeoutExpired:
        return record(name, False, outcome="test timeout", requests=list(mock.events))
    events = list(mock.events)
    success = p.returncode == 0 and b"MOCK_OK" in p.stdout
    if name == "command":
        passed = p.returncode == 0 and b"SPIKE_READY" in p.stdout and not events
    elif expect == "blocked":
        passed = not events and p.returncode != 0 and any(x in (p.stdout + p.stderr) for x in [b"403", b"Routing failed", b"Unknown model", b"Mock unavailable"])
    elif expect == "native":
        passed = success and len(events) == 1 and events[0]["server"] == "A" and events[0].get("key") == "native" and events[0].get("model") == model and not events[0]["wrong_marker"]
    else:
        passed = bool(events) and all(external_request(e) for e in events)
        if mode in ["error", "redirect"]:
            passed = passed and p.returncode != 0
        else:
            passed = passed and success and (mode != "tool" or
                     (len(events) == 2 and events[1]["result"] and events[1]["fixture_read"]))
    record(name, passed, exit=p.returncode, requests=events)


def external_request(e):
    return (e["server"] == "B" and e["kind"] == "messages" and e["key"] == "external"
            and not e["wrong_marker"] and not e["bearer"] and e["model"] == "test" and e["stream"])

def cancel():
    isolated_home("cancel")
    mock.mode = "cancel"
    mock.events.clear()
    args = ["claude", *plugin_args("none"), "--model", mock.EXTERNAL, "-p", "sample"]
    with subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as p:
        started = mock.stream_started.wait(15)
        if p.poll() is None:
            p.send_signal(signal.SIGINT)
        closed = mock.stream_closed.wait(10)
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            closed = False
    record("cancel", started and closed and len(mock.events) == 1 and external_request(mock.events[0]),
           started=started, closed=closed, requests=list(mock.events))

def picker(static):
    conf = isolated_home("static" if static else "dynamic")
    settings = conf / "settings.json"
    if static:
        row = dict(model=mock.EXTERNAL, label="File Control")
        settings.write_text(json.dumps({"modelPicker": {"options": [row]}}))
    mock.events.clear()
    pid, fd = terminal.start(*plugin_args("none"))

    def key(data, delay=0.5):
        os.write(fd, data)
        return terminal.read(fd, delay)

    try:
        initial = terminal.read(fd, 4)
        if "trustthisfolder" in initial.lower().replace(" ", ""):
            key(b"\x1b[B")
            key(b"\r", 3)
        key(b"/model")
        menu = key(b"\r", 2).replace(" ", "")
        native = all(x in menu for x in ("Default", "Opus", "Sonnet", "Haiku"))
        label = "FileControl" if static else "MockModel-OpenCCModels"
        present = label in menu
        record("file_picker" if static else "dynamic_picker", native and present,
               native_visible=native, custom_visible=present, requests=list(mock.events))
        if not static or not present:
            return
        key(b"\x1b[A")
        key(b"\r", 2)
        saved = settings.exists() and json.loads(settings.read_text()).get("model") == mock.EXTERNAL
        record("selection_saved", saved)
        if not saved:
            return
        key(b"sample")
        output = key(b"\r", 8).replace(" ", "")
        record("interactive_route", bool(mock.events) and all(external_request(e) for e in mock.events)
               and "MOCK_OK" in output, requests=list(mock.events),
               login_notice="notloggedin" in output.lower(), received_text="MOCK_OK" in output)
    finally:
        terminal.stop(pid, fd)
    mock.events.clear()
    p = subprocess.run(["claude","-p","sample"],capture_output=True,timeout=35)
    record("restart_without_mod", p.returncode != 0 and not mock.events, exit=p.returncode, requests=list(mock.events))


if __name__ == "__main__":
    assert Path.cwd() == WORK / "project"
    assert subprocess.check_output(["ip", "-o", "link"]).count(b"\n") == 1
    assert b"lo:" in subprocess.check_output(["ip", "-o", "link"])
    assert os.environ["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:18381"
    assert os.environ["ANTHROPIC_API_KEY"] == "mock-native-only"
    Path("spike-fixture.txt").write_text("synthetic tool output")
    mock.listen()
    picker(False)
    picker(True)
    record("generated_types", (PLUGIN/".claude-plugin/types/claude-code/index.d.ts").exists())
    run_case("command")
    run_case("native", model="claude-sonnet-4-6", expect="native")
    run_case("external", expect="external")
    for mode in ("tool","error","redirect"):
        run_case(mode, mode=mode, expect="external")
    cancel()
    run_case("unknown", model="openccmodels/mock/unknown")
    for case in ("missing","disconnected","throw","invalid","double","broken","absent","timeout"):
        run_case(case, fault=case)
    run_case("saved_without_mod", model=None, fault="absent")
    sys.exit(int(any(r["status"] == "FAIL" for r in results.values())))
