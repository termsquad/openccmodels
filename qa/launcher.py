# Appended after the shared routing fixture. Observe only model metadata.
tracefile = project / "switches"
obs = LAB / "trace.py"
obs.write_text(
    """import sys,json
d=json.load(sys.stdin)
with open('PATH','a') as f:
 print(json.dumps([d.get(k) for k in ('hook_event_name','source','from_model','to_model','requested_model')]+[d.get('session_id')]),file=f)
""".replace("PATH", str(tracefile))
)
obs.chmod(0o644)
for e in ["PreModelSwitch", "PostModelSwitch", "SessionStart", "UserPromptSubmit"]:
    conf["hooks"].setdefault(e, []).append(
        dict(hooks=[dict(type="command", command="python3 " + str(obs))])
    )
write_config(conf)


def trace(name):
    lines = (
        [json.loads(line) for line in tracefile.read_text().splitlines()]
        if tracefile.exists()
        else []
    )
    tracefile.unlink(missing_ok=True)
    save("trace_" + name, [r[:-1] for r in lines])
    return lines


def headless(name, args):
    old = reset()
    result = invoke([*args, "-p", "TURN_MARKER_3"])
    report(
        name,
        old,
        ok=result["ok"],
        timeout=result["timeout"],
        rc=result["rc"],
        prior=any(e["prior"] for e in EVENTS),
    )
    events = trace(name)
    if name != "invalid_pin":
        assert any(e[:2] == ["SessionStart", "resume"] and e[-1] == first for e in events)


def slash(name):
    old = reset()
    pid, fd = shell()
    try:
        ready(fd)
        restored = enter(fd, "/resume " + first, 3)
        seen = any(
            e[:2] == ["SessionStart", "resume"] and e[-1] == first
            for e in map(json.loads, tracefile.read_text().splitlines())
        )
        if not seen:
            print("resume screen", restored[-400:])
        assert seen
        response = enter(fd, "TURN_MARKER_2", 4)
    finally:
        close_session(pid, fd)
    report(
        name,
        old,
        completed=any(2 in e["markers"] for e in EVENTS) and "MOCK_OK" in response,
        blocked=not (EVENTS or nonstream or wire) and "403" in response,
        restored=seen,
        prior=any(e["prior"] for e in EVENTS),
    )
    events = trace(name)
    assert any(e[0] == "UserPromptSubmit" and e[-1] == first for e in events)


conflict()
first = interactive("picker", [], pick="6", marker=0)
trace("picker")
interactive("continue", ["--continue"])
trace("continue")
interactive("resume", ["--resume", first])
trace("resume")
# Exercise internal resume before any historical error can be redrawn.
slash("slash")
conflict(extra={"ANTHROPIC_MODEL": MODELS[0]})
slash("slash_changed")
conflict(extra={"ANTHROPIC_MODEL": MODELS[0]})
headless("continue_changed", ["--continue"])
headless("resume_changed", ["--resume", first])
headless("other_external", ["--resume", first, "--model", MODELS[2]])
headless("exact", ["--resume", first, "--model", MODELS[1]])
conflict()
doc = json.loads(local.read_text())
local.write_text(json.dumps({**doc, "availableModels": [MODELS[0]]}))
headless("excluded", ["--resume", first])
conflict()
headless(
    "invalid_pin",
    ["--settings", '{"env":{"ANTHROPIC_BASE_URL":"https://127.0.0.1:19006"}}', "--resume", first],
)
headless("after_denials", ["--resume", first])
headless("recover", ["--resume", first, "--model", MODELS[1]])
client_binary = str(LAB / "claude")
conflict(False, False)
headless("direct", ["--resume", first, "--model", MODELS[1]])
headless("direct_changed", ["--resume", first, "--model", MODELS[0]])
conflict()
headless("direct_bypass", ["--resume", first])
left.shutdown()
right.shutdown()


def denied(label):
    row = RESULT[label]
    return (
        not any(row[k] for k in ("ports", "alternate", "nonstream", "ok", "timeout"))
        and row["rc"] != 0
    )


def correct(label):
    row = RESULT[label]
    return (
        set(row["ports"]) == {19001}
        and not row["alternate"]
        and set(row["nonstream"]) <= {19001}
        and row["auth"]
        and row["prior"]
        and row["sources"] == "on/on"
        and row.get("ok", row.get("completed"))
    )


checks = {
    "preserved": all(r.get("files_unchanged", True) for r in RESULT.values() if isinstance(r, dict))
    and original_hash() == digest,
    "picker": correct("picker")
    and [e[:2] for e in RESULT["trace_picker"] if e[0].endswith("ModelSwitch")]
    == [["PreModelSwitch", "picker"], ["PostModelSwitch", "picker"]],
    "resumed": all(
        correct(k) for k in ("continue", "resume", "exact", "recover", "direct", "slash")
    ),
    "no_change": all(denied(k) for k in ("other_external", "direct_changed", "invalid_pin")),
    "automatic": all(
        denied(k) or correct(k)
        for k in ("resume_changed", "excluded", "continue_changed", "after_denials")
    ),
    "internal": correct("slash_changed")
    or (
        RESULT["slash_changed"]["blocked"]
        and RESULT["slash_changed"]["restored"]
        and not any(
            RESULT["slash_changed"][k] for k in ("ports", "nonstream", "alternate", "completed")
        )
    ),
    "direct_control": RESULT["direct_bypass"]["alternate"] == [19006]
    and RESULT["direct_bypass"]["prior"],
}
save("checks", checks)
save("outside_launcher_safe", not bool(RESULT["direct_bypass"]["alternate"]))
assert all(checks.values()), [k for k, v in checks.items() if not v]
