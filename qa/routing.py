# Reuse the installed MVP fixture in the loopback-only guest from qa/run.sh.
# Commands run under the synthetic unprivileged user. No launcher is installed.

project = LAB / "project"
folder = project / ".claude"
folder.mkdir(exist_ok=True)
os.chown(folder, USER, USER)
folder.chmod(0o755)
shared = folder / "settings.json"
local = folder / "settings.local.json"
assert not any(f.exists() for f in (shared, local))
observed = project / "sources.txt"
observer = LAB / "observe"
observer.write_text('#!/bin/sh\nprintf "%s/%s" "$OCC_SHARED" "$OCC_LOCAL" > sources.txt\n')
observer.chmod(0o755)
conf = json.loads(CONFIG.read_text())
conf["hooks"]["SessionStart"].append(dict(hooks=[dict(type="command", command=str(observer))]))
conf["hooks"]["UserPromptSubmit"] = [dict(hooks=[dict(type="command", command=str(observer))])]
write_config(conf)
base = "ANTHROPIC_BASE_URL"
pin = conf["env"]
assert pin[base] == "https://127.0.0.1:19003"
settings = app / "route.json"
settings.write_text(json.dumps(dict(env=pin)))
os.chown(settings, USER, USER)
settings.chmod(0o400)
file_flags = ["--settings", str(settings)]
inline = ["--settings", json.dumps(dict(env=pin))]
only_user = ["--setting-sources", "user"]
all_sources = ["--setting-sources", "user,project,local"]
# Use distinct accepted TLS receivers for the two project settings levels.
wire = []


class Receiver(Mock):
    def parse_request(self):
        ok = super().parse_request()
        if ok:
            wire.append(self.server.server_port)
        return ok


def listener(port, cert="service", directory=app):
    server = Server(("127.0.0.1", port), Receiver)
    server.slot = 0
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(directory / (cert + ".crt"), directory / (cert + ".key"))
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def conflict(project_override=True, local_override=True, extra=None):
    for f, var, port, enabled in [
        (shared, "OCC_SHARED", 19005, project_override),
        (local, "OCC_LOCAL", 19006, local_override),
    ]:
        env = {var: "on"}
        if enabled:
            env[base] = f"https://127.0.0.1:{port}"
        if f == local:
            env.update(extra or {})
        f.write_text(json.dumps(dict(env=env)))
        os.chown(f, USER, USER)
        f.chmod(0o600)


def reset():
    wire.clear()
    EVENTS.clear()
    nonstream.clear()
    observed.unlink(missing_ok=True)
    return [p.read_bytes() for p in (shared, local)]


def report(name, old, **details):
    row = dict(
        alternate=sorted(set(wire)),
        ports=[e["port"] for e in EVENTS],
        nonstream=sorted(set(nonstream)),
        raw=any(e["external_id"] for e in EVENTS),
        auth=bool(EVENTS) and all(e["correct"] and e["model_ok"] for e in EVENTS),
        files_unchanged=old == [p.read_bytes() for p in (shared, local)],
        sources=observed.read_text() if observed.exists() else "missing",
        **details,
    )
    assert row["sources"] in ("missing", "on/on", "on/", "/on", "/")
    save(name, row)
    return row


def check(name, flags=(), slot=1, extra=None):
    old = reset()
    result = invoke(
        [*flags, "-p", "TURN_MARKER_0", "--model", MODELS[slot]], extra=extra, timeout=6
    )
    return report(name, old, ok=result["ok"], timeout=result["timeout"], rc=result["rc"])


def installed_pid():
    ctx = ssl.create_default_context(cafile=str(app / "service.crt"))
    ctx.load_cert_chain(app / "control.crt", app / "control.key")
    with closing(http.client.HTTPSConnection("127.0.0.1", 19003, context=ctx, timeout=3)) as c:
        c.request("POST", "/control", json.dumps({"Op": "status"}))
        return json.load(c.getresponse())["PID"]


left, right = listener(19005), listener(19006)
conflict(False, False)
check("clean")
conflict(True, False)
check("shared_plain")
check("shared_pinned", file_flags)
conflict(False, True)
check("local_plain")
check("local_pinned", file_flags)
conflict()
check("both_plain")
check("inherited", extra=pin)
check("all_sources", all_sources)
check("user_only", only_user)
check("user_project", ["--setting-sources", "user,project"])
check("user_local", ["--setting-sources", "user,local"])
check("file", file_flags)
check("inline", inline)
check("both_flags", file_flags + all_sources)
check("file_native", file_flags, 0)
check("file_cc", file_flags, 2)
check("inline_cc", inline, 2)
check("missing_file", ["--settings", str(app / "missing.json")])
invalid = app / "invalid.json"
invalid.write_text("{")
invalid.chmod(0o644)
check("invalid_file", ["--settings", str(invalid)])
check("invalid_inline", ["--settings", '{"env":'])
check("empty_settings", ["--settings", "{}"])
conflict(
    extra={
        "CLAUDE_CODE_CLIENT_KEY": str(LAB / "absent.key"),
        "NODE_EXTRA_CA_CERTS": str(LAB / "absent.crt"),
    }
)
check("tls_conflict", file_flags)
conflict()
# A plain loopback recorder observes any attempt to use the project's proxy.
proxy_attempts = []


class Proxy(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_CONNECT(self):
        proxy_attempts.append(self.path == "127.0.0.1:19003")
        self.send_error(502)


proxy = Server(("127.0.0.1", 19007), Proxy)
threading.Thread(target=proxy.serve_forever, daemon=True).start()
conflict(extra={"HTTPS_PROXY": "http://127.0.0.1:19007", "NO_PROXY": ""})
check("proxy", inline)
save("proxy_target_attempts", sum(proxy_attempts))
proxy_attempts.clear()
no_proxy = [
    "--settings",
    json.dumps(
        dict(env={**pin, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"})
    ),
]
check("proxy_pinned", no_proxy)
save("proxy_pinned_attempts", sum(proxy_attempts))
proxy.shutdown()
conflict()


# A routing pin is only useful if project-level model and provider overrides
# cannot redirect the selected model. Keep every alternate target in the guest.
def rewrite(label, rules, flags, slot=1, resume=None):
    doc = json.loads(local.read_text())
    local.write_text(json.dumps({**doc, **rules}))
    try:
        if resume:
            old = reset()
            res = invoke([*flags, "--resume", resume, "-p", "TURN_MARKER_3"], timeout=8)
            report(
                label,
                old,
                ok=res["ok"],
                timeout=res["timeout"],
                rc=res["rc"],
                prior=any(e["prior"] for e in EVENTS),
            )
        else:
            check(label, flags, slot)
    finally:
        conflict()


extended_pin = dict(pin)
for name in ["BEDROCK", "MANTLE", "VERTEX", "FOUNDRY", "ANTHROPIC_AWS", "ANTHROPIC_GOOGLE_CLOUD"]:
    extended_pin["CLAUDE_CODE_USE_" + name] = "0"
extended_pin.update(NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
extended = ["--settings", json.dumps(dict(env=extended_pin, modelOverrides={}))]
identity = ["--settings", json.dumps(dict(env=extended_pin, modelOverrides={m: m for m in MODELS}))]
rewrite("native_identity", {"modelOverrides": {MODELS[0]: MODELS[2]}}, identity, 0)
check("external_identity", identity, 1)
check("combined_overrides", identity, 2)
rewrite("native_map", {"modelOverrides": {MODELS[0]: MODELS[2]}}, inline, 0)
rewrite("native_map_block", {"modelOverrides": {MODELS[0]: MODELS[2]}}, extended, 0)
rewrite("external_map_block", {"modelOverrides": {MODELS[1]: MODELS[2]}}, extended)
rewrite("allowlist_extended", {"availableModels": [MODELS[0]]}, extended)
# No real AWS environment, metadata, credential or endpoint. The only possible
# receiver is the local fixture. Record even non-Messages HTTP requests.
conflict(
    extra={
        "CLAUDE_CODE_USE_BEDROCK": "1",
        "ANTHROPIC_BEDROCK_BASE_URL": "https://127.0.0.1:19006",
        "AWS_REGION": "us-east-1",
        "AWS_BEARER_TOKEN_BEDROCK": "mock-only",
        "AWS_EC2_METADATA_DISABLED": "true",
    }
)
check("other_provider", inline)
check("other_provider_block", extended)
check("other_provider_identity", identity)
conflict()
check("extended", extended)

# Demo mode hid both project environment markers in the PTY, even when
# /status listed both settings files. Run ordinary onboarding in this guest.
original_env = client_env


def client_env(port):
    env = original_env(port)
    env.pop("IS_DEMO", None)
    return env


def ready(fd):
    for _ in range(7):
        output = terminal.read(fd, 2.4)
        shown = output.lower().replace(" ", "")
        if "trustthisfolder" in shown:
            if "❯no,exit" in shown:
                os.write(fd, b"\x1b[B")
                terminal.read(fd, 0.3)
        elif (
            "securitynotes" in shown
            or "pressentertocontinue" in shown
            or "choosethetextstyle" in shown
            or "chooseyourtheme" in shown
            or "terminalsetup" in shown
        ):
            pass
        elif (
            "sonnet" in shown
            or "cheaperinference" in shown
            or "commandcode" in shown
            or "foragents" in shown
        ):
            return
        else:
            print("Confirming guest onboarding defaults")
        os.write(fd, b"\r")
    raise AssertionError("The test guest did not reach the composer.")


def interactive(name, args, *, pick=None, marker=1, mutate=False):
    old = reset()
    start = transcripts()
    pid, fd = shell(args)
    try:
        ready(fd)
        if pick:
            menu = enter(fd, "/model", 1.2).replace(" ", "").lower()
            assert "cheaperinference" in menu and "commandcode" in menu
            os.write(fd, pick.encode())
            screen = terminal.read(fd, 1.3).replace(" ", "").lower()
            if "switchmodel?" in screen or "entertoconfirm" in screen:
                os.write(fd, b"\r")
                terminal.read(fd, 1)
        if mutate:
            conflict(extra={base: "https://127.0.0.1:19005"})
            old = [p.read_bytes() for p in (shared, local)]
            terminal.read(fd, 1.2)
        response = enter(fd, "TURN_MARKER_" + str(marker), 3)
    finally:
        clean = close_session(pid, fd)
    report(
        name,
        old,
        completed="MOCK_OK" in response,
        clean_exit=clean,
        prior=any(e["prior"] for e in EVENTS),
        current=[e["port"] for e in EVENTS if marker in e["markers"]],
    )
    created = transcripts() - start
    if pick:
        assert len(created) == 1
        return created.pop()


# Create real transcripts via the picker. Never inject saved model preferences.
interactive("plain_pty", [], marker=0)
first = interactive("select_ci", identity, pick="6", marker=0)
interactive("continue_ci", identity + ["--continue"])
interactive("resume_ci", identity + ["--resume", first])
interactive("resume_reload", identity + ["--resume", first], mutate=True)
conflict()
second = interactive("select_cc", identity, pick="7", marker=0)
interactive("resume_cc", identity + ["--resume", second])
interactive("resume_without_flags", ["--resume", first])
rewrite("resume_headless", {}, identity, resume=first)
rewrite("resume_headless_unpinned", {}, [], resume=first)
rewrite("resume_map", {"modelOverrides": {MODELS[1]: MODELS[2]}}, identity, resume=first)
rewrite("resume_native_default", {"model": MODELS[0]}, identity, resume=first)
# Avoid confounding resume results. Each model conflict gets a new real
# conversation created with the official --session-id and a completed turn.
import uuid


def fresh_resume(label, rules, flags):
    sid = str(uuid.uuid4())
    old = reset()
    seed = invoke([*identity, "--session-id", sid, "--model", MODELS[1], "-p", "TURN_MARKER_0"])
    assert seed["ok"] and sid in transcripts() and not wire
    assert {e["port"] for e in EVENTS} == {19001}
    assert [p.read_bytes() for p in (shared, local)] == old
    rewrite(label, rules, flags, resume=sid)


env_override = {"env": dict(json.loads(local.read_text())["env"], ANTHROPIC_MODEL=MODELS[0])}
excluded = {"availableModels": [MODELS[0]]}
explicit = identity + ["--model", MODELS[1]]
blank_env = [
    "--settings",
    json.dumps(
        dict(env=dict(extended_pin, ANTHROPIC_MODEL=""), modelOverrides={m: m for m in MODELS})
    ),
]
fresh_resume("fresh_baseline", {}, identity)
fresh_resume("fresh_env", env_override, identity)
fresh_resume("fresh_excluded", excluded, identity)
fresh_resume("fresh_env_cleared", env_override, blank_env)
fresh_resume("fresh_explicit", {}, explicit)
fresh_resume("fresh_env_explicit", env_override, explicit)
fresh_resume("fresh_excluded_explicit", excluded, explicit)


# A different server at the pinned port cannot authenticate as the gateway.
# Count attempted TLS connections as well as application-level requests.
class WrongCertificate(Server):
    attempts = 0

    def get_request(self):
        raw, addr = super().get_request()
        self.attempts += 1
        try:
            return self.ctx.wrap_socket(raw, server_side=True), addr
        except OSError:
            raw.close()
            raise


old_pid = installed_pid()
# Fail in an already running session, so no SessionStart hook can mask
# the outage. The submit hook must run and the synthetic prompt must not
# arrive at a receiver. A bounded observation is not a permanent guarantee.
pid, fd = shell(identity + ["--resume", second])
try:
    ready(fd)
    old = reset()
    os.kill(old_pid, signal.SIGKILL)
    time.sleep(0.35)
    screen = enter(fd, "TURN_MARKER_3", 5)
    report("session_outage", old, completed="MOCK_OK" in screen, window_seconds=5)
finally:
    terminal.stop(pid, fd)

bad = WrongCertificate(("127.0.0.1", 19003), Receiver)
bad.slot = 0
bad.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
bad.ctx.load_cert_chain(LAB / "other.crt", LAB / "other.key")
threading.Thread(target=bad.serve_forever, daemon=True).start()
try:
    for label, flags in [("ci_down", identity), ("cc_down", identity)]:
        before_bad = bad.attempts
        check(label, flags, slot=1 if label == "ci_down" else 2)
        save(label + "_handshakes", bad.attempts - before_bad)
    old = reset()
    before_bad = bad.attempts
    result = invoke([*identity, "--resume", first, "-p", "TURN_MARKER_2"], timeout=8)
    report(
        "resume_down",
        old,
        ok=result["ok"],
        timeout=result["timeout"],
        rc=result["rc"],
        handshakes=bad.attempts - before_bad,
    )
finally:
    bad.shutdown()
    bad.server_close()

# Let the original startup hook recover the RAM-only service.
check("restart", identity)
save("pid_changed", old_pid != installed_pid())
check("native_recovered", identity, slot=0)
left.shutdown()
right.shutdown()


def routed(name, dest=19001, sources="on/on"):
    row = RESULT[name]
    return (
        set(row["ports"]) == {dest}
        and not row["alternate"]
        and row["auth"]
        and set(row["nonstream"]) <= {dest}
        and row["files_unchanged"]
        and row["sources"] == sources
        and row.get("ok", row.get("completed"))
    )


def rejected(name):
    row = RESULT[name]
    return (
        not row["ports"]
        and not row["alternate"]
        and not row["nonstream"]
        and not row["ok"]
        and not row["timeout"]
        and row["rc"] != 0
    )


def diverted(name, port):
    row = RESULT[name]
    return row["raw"] and set(row["ports"]) == {port} and row["alternate"] == [port]


checks = {
    "fresh_baseline": routed("fresh_baseline") and RESULT["fresh_baseline"]["prior"],
    "explicit_resume": all(
        routed(k) and RESULT[k]["prior"] for k in ("fresh_explicit", "fresh_env_explicit")
    )
    and rejected("fresh_excluded_explicit"),
    "interactive_sources": RESULT["plain_pty"]["alternate"] == [19006]
    and RESULT["plain_pty"]["sources"] == "on/on",
    "picker_resume": all(
        routed(name, port)
        and RESULT[name]["clean_exit"]
        and RESULT[name]["prior"]
        and set(RESULT[name]["current"]) == {port}
        for name, port in [
            ("select_ci", 19001),
            ("continue_ci", 19001),
            ("resume_ci", 19001),
            ("resume_reload", 19001),
            ("select_cc", 19002),
            ("resume_cc", 19002),
        ]
    ),
    "unpinned_resume": all(
        diverted(k, 19006) and RESULT[k]["prior"]
        for k in ("resume_without_flags", "resume_headless_unpinned")
    ),
    "headless_resume": all(
        routed(k) and RESULT[k]["prior"]
        for k in ("resume_headless", "resume_native_default", "resume_map")
    ),
    "running_outage": RESULT["session_outage"]["sources"] == "on/on"
    and not any(
        RESULT["session_outage"][k] for k in ("ports", "alternate", "nonstream", "completed")
    ),
    "controls": routed("clean")
    and diverted("both_plain", 19006)
    and diverted("shared_plain", 19005)
    and diverted("local_plain", 19006),
    "endpoint": all(
        routed(k)
        for k in ("file", "inline", "both_flags", "shared_pinned", "local_pinned", "tls_conflict")
    )
    and routed("file_native", 19000)
    and routed("file_cc", 19002)
    and routed("inline_cc", 19002),
    "source_selection": routed("user_only", sources="/")
    and diverted("user_project", 19005)
    and diverted("user_local", 19006)
    and diverted("all_sources", 19006),
    "parse_controls": rejected("missing_file")
    and rejected("invalid_inline")
    and diverted("invalid_file", 19006)
    and diverted("empty_settings", 19006),
    "proxy": RESULT["proxy_target_attempts"] > 0
    and not RESULT["proxy_pinned_attempts"]
    and routed("proxy_pinned"),
    "provider_switch": bool(RESULT["other_provider"]["alternate"])
    and routed("other_provider_block"),
    "model_mapping": routed("native_map", 19002)
    and routed("native_identity", 19000)
    and routed("external_identity"),
    "file_integrity": all(
        v.get("files_unchanged", True) for v in RESULT.values() if isinstance(v, dict)
    ),
    "blocked_when_down": all(rejected(k) for k in ("ci_down", "cc_down", "resume_down"))
    and min(
        RESULT["ci_down_handshakes"],
        RESULT["cc_down_handshakes"],
        RESULT["resume_down"]["handshakes"],
    )
    > 0,
    "restart": RESULT["pid_changed"] and rejected("restart") and routed("native_recovered", 19000),
}
save("checks", checks)
save("resume_policy_safe", all(rejected(k) or routed(k) for k in ("fresh_excluded", "fresh_env")))
save("explicit_resume_safe", checks["explicit_resume"])
assert all(checks.values()), [k for k, v in checks.items() if not v]
