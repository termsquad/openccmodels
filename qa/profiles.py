# Appended to the loopback-only routing harness. No profile is inherited.
import uuid

assert "CLAUDE_CONFIG_DIR" not in client_env(19003)
conflict()


def ids(root):
    return {f.stem for f in (root / "projects").glob("*/*.jsonl") if len(f.stem) == 36}


def turn(label, args, extra=None, text="TURN_MARKER_1"):
    old = reset()
    result = invoke([*args, "-p", text], extra=extra, timeout=12)
    return report(
        label,
        old,
        ok=result["ok"],
        timeout=result["timeout"],
        rc=result["rc"],
        prior=any(e["prior"] for e in EVENTS),
        native_history=any(e.get("original") for e in EVENTS),
    )


def correct(row):
    return (
        row["ok"]
        and set(row["ports"]) == {19001}
        and row["prior"]
        and not row["alternate"]
        and row["auth"]
    )


def refused(row):
    return (
        not any(row[k] for k in ("ok", "timeout", "ports", "alternate", "nonstream", "prior"))
        and row["rc"] != 0
    )


def new_child(previous):
    new = transcripts() - previous
    assert len(new) == 1
    return new.pop()


tracefile = project / "starts"
obs = LAB / "trace.py"
obs.write_text(
    """import sys,json
d=json.load(sys.stdin)
with open('PATH','a') as f:
 print(json.dumps([d.get('source'),d.get('model'),sorted(d),d.get('session_id')]),file=f)
""".replace("PATH", str(tracefile))
)
obs.chmod(0o644)
conf["hooks"]["SessionStart"].append(
    dict(hooks=[dict(type="command", command="python3 " + str(obs))])
)
write_config(conf)


def starts(label, ident=None):
    rows = (
        [json.loads(row) for row in tracefile.read_text().splitlines()]
        if tracefile.exists()
        else []
    )
    tracefile.unlink(missing_ok=True)
    save("start_" + label, [r[:-1] + [r[-1] == ident] for r in rows])


parent = interactive("picker", [], pick="6", marker=0)
starts("picker", parent)
assert set(RESULT["picker"]["current"]) == {19001}
assert correct(turn("resume", ["--resume", parent]))
assert correct(turn("continue", ["--continue"]))
starts("resumes", parent)
old = transcripts()
fork = turn("fork", ["--resume", parent, "--fork-session"])
fork_id = new_child(old)
starts("fork", fork_id)
assert refused(fork)
assert refused(turn("resume_fork", ["--resume", fork_id]))
old = transcripts()
derived = turn("nested_fork", ["--continue", "--fork-session"])
derived_id = new_child(old)
starts("nested", derived_id)
assert refused(derived)


def branch(label):
    old = transcripts()
    reset()
    pid, fd = shell(["--resume", parent])
    try:
        ready(fd)
        enter(fd, "/branch " + label, 3)
        response = enter(fd, "TURN_MARKER_2", 4)
    finally:
        close_session(pid, fd)
    save(
        label,
        dict(
            prior=any(e["prior"] for e in EVENTS),
            sent=any(2 in e["markers"] for e in EVENTS),
            ports=[e["port"] for e in EVENTS],
            blocked=not (EVENTS or wire or nonstream) and "403" in response,
        ),
    )
    ident = new_child(old)
    starts(label, ident)
    return ident


branch_id = branch("branch")
assert RESULT["branch"]["blocked"]
assert refused(turn("resume_branch", ["--resume", branch_id]))
# Project settings must not choose the directory used for transcripts.
conflict(extra={"CLAUDE_CONFIG_DIR": str(default_config.parent)})
assert correct(turn("project_profile_override", ["--resume", parent]))
conflict(extra={"ANTHROPIC_MODEL": MODELS[0]})
old = transcripts()
changed = turn("changed_fork", ["--resume", parent, "--fork-session"])
changed_id = new_child(old)
starts("changed_fork", changed_id)
changed_branch = branch("changed_branch")
assert refused(turn("pinned_fork", ["--resume", parent, "--fork-session", "--model", MODELS[1]]))
save("branch_blocked", RESULT["changed_branch"]["blocked"])
save("fork_blocked", refused(changed))
for op in ["fork", "nested", "branch", "changed_fork", "changed_branch"]:
    assert any(row[0] == "fork" and row[-1] for row in RESULT["start_" + op])

conflict()
protected = transcripts()
save(
    "separation",
    dict(
        default_unchanged=snapshot_default() == untouched,
        children=len({parent, branch_id, fork_id, derived_id}) == 4,
        transcript_count=len(protected),
        default_overlap=bool(protected & ids(default_config.parent)),
    ),
)
assert RESULT["separation"]["default_unchanged"]

# Exercise the stock binary with no OpenCCModels environment. Trust only
# the synthetic TLS receiver for this disposable default-profile control.
client_binary = str(binary)
native_id = str(uuid.uuid4())
native_env = dict(
    NODE_EXTRA_CA_CERTS=str(app / "service.crt"), ANTHROPIC_BASE_URL="https://127.0.0.1:19006"
)


def native(label, args, text="ORDINARY_CONTINUATION"):
    return turn(label, args, native_env, text)


native_seed = native(
    "original_seed", ["--session-id", native_id, "--model", MODELS[0]], "ORIGINAL_ONLY_MARKER"
)
assert native_seed["ok"] and native_id in ids(default_config.parent)
# Give the isolated profile the newest turn before asking the default to continue.
client_binary = "claude"
# Watch the original CLI alone before attributing changes to another process.
stock_initial = snapshot_default()


def delta(old, new):
    diff = {p for p in set(old) | set(new) if old.get(p) != new.get(p)}
    daemon = str(default_config.parent / "daemon.json")
    return dict(
        other_files=len(diff - {daemon}),
        daemon_changed=daemon in diff,
        daemon_before=len(old.get(daemon, b"")),
        daemon_after=len(new.get(daemon, b"")),
    )


# No launcher invocation during this observation window.
time.sleep(15)
stock_before = snapshot_default()
save("stock_only", delta(stock_initial, stock_before))
assert correct(turn("newest_isolated", ["--resume", parent, "--model", MODELS[1]]))
time.sleep(3)
stock_after = snapshot_default()
save("after_isolated_resume", delta(stock_before, stock_after))
save("stock_byte_preservation", stock_after == stock_before)
daemon = default_config.parent / "daemon.json"
save(
    "daemon",
    dict(
        exists=daemon.exists(),
        empty_object=daemon.exists() and daemon.read_bytes() == b"{}",
        mode=oct(daemon.stat().st_mode & 0o777) if daemon.exists() else None,
    ),
)
assert RESULT["after_isolated_resume"]["other_files"] == 0
client_binary = str(binary)
for name, ident in [
    ("parent", parent),
    ("fork", fork_id),
    ("nested", derived_id),
    ("branch", branch_id),
    ("changed_fork", changed_id),
    ("changed_branch", changed_branch),
]:
    native("original_" + name, ["--resume", ident])
conflict(extra={"CLAUDE_CONFIG_DIR": str(CONFIG.parent)})
native("original_project_override", ["--resume", parent])
conflict()
native("original_fork_attempt", ["--resume", parent, "--fork-session"])
native("original_continue", ["--continue"])
native("original_explicit", ["--resume", native_id])
native("original_continue_fork", ["--continue", "--fork-session"])
save(
    "isolated",
    not bool(protected & ids(default_config.parent))
    and all(
        refused(RESULT["original_" + key])
        for key in [
            "parent",
            "fork",
            "nested",
            "branch",
            "changed_fork",
            "changed_branch",
            "fork_attempt",
            "project_override",
        ]
    ),
)
save(
    "native_controls",
    all(
        RESULT[label]["ok"] and RESULT[label]["native_history"] and not RESULT[label]["prior"]
        for label in ["original_continue", "original_explicit", "original_continue_fork"]
    ),
)
# Check the stock interactive picker and an explicit /resume attempt.
ordinary = client_env(19003)
for k in MANAGED:
    ordinary.pop(k)
ordinary.pop("ANTHROPIC_API_KEY")
ordinary.update(native_env)


def stock(args):
    old_cwd = os.getcwd()
    os.chdir("project")
    try:
        return terminal.start(
            *unprivileged(USER),
            "/usr/bin/env",
            "-i",
            *[k + "=" + v for k, v in ordinary.items()],
            str(binary),
            *args,
        )
    finally:
        os.chdir(old_cwd)


# A distinct interactive row makes an empty or unloaded menu inconclusive.
pid, fd = stock([])
try:
    ready(fd)
    reset()
    enter(fd, "VISIBLE_NATIVE_ROW", 3)
    assert EVENTS and not any(e["prior"] for e in EVENTS)
    enter(fd, "/rename VISIBLE_NATIVE_ROW", 1.5)
finally:
    close_session(pid, fd)
pid, fd = stock(["--resume", native_id])
try:
    ready(fd)
    menu = enter(fd, "/resume", 2)

    os.write(fd, b"\x1b")
    terminal.read(fd, 1)
    screen = enter(fd, "/resume " + parent, 3)

    reset()
    reply = enter(fd, "ORDINARY_CONTINUATION", 3)
    save(
        "original_interactive",
        dict(
            ordinary="VISIBLE_NATIVE_ROW" in menu,
            missing="notfound" in screen.lower().replace(" ", ""),
            hidden="TURN_MARKER_0" not in menu + screen + reply and "changed_branch" not in menu,
            retained=any(e["original"] for e in EVENTS),
            leaked=any(e["prior"] for e in EVENTS),
        ),
    )
finally:
    close_session(pid, fd)
row = RESULT["original_interactive"]
save(
    "profile_isolation",
    RESULT["isolated"]
    and RESULT["native_controls"]
    and row["ordinary"]
    and row["missing"]
    and row["hidden"]
    and row["retained"]
    and not row["leaked"],
)
# Negative control only. An unconfined caller that inherits the same directory
# is using the same profile. This is outside the ordinary direct launch case.
shared_profile = turn(
    "shared_profile_control",
    ["--resume", fork_id, "--model", MODELS[1]],
    dict(native_env, CLAUDE_CONFIG_DIR=str(CONFIG.parent)),
)
save(
    "inherited_context_observed", shared_profile["prior"] and shared_profile["alternate"] == [19006]
)
# Exercise a real launch with the admission hook missing. Keep the route intact.
client_binary = "claude"
hooks = conf["hooks"]["SessionStart"]
conf["hooks"]["SessionStart"] = hooks[1:]
write_config(conf)
try:
    assert refused(turn("no_start_hook", ["--model", MODELS[1]]))
    assert refused(turn("no_hook_child", ["--resume", branch_id, "--model", MODELS[1]]))
finally:
    conf["hooks"]["SessionStart"] = hooks
    write_config(conf)

# A background fork uses a separate Claude process. Require a real child
# event and try to resume its transcript after the observation window.
starts("before_background")
conflict(extra={"ANTHROPIC_MODEL": MODELS[0]})
reset()
old = transcripts()
pid, fd = shell(["--resume", parent])
try:
    ready(fd)
    enter(fd, "/fork TURN_MARKER_3", 10)
finally:
    close_session(pid, fd)
time.sleep(5)
background_id = new_child(old)
starts("background", background_id)
assert any(row[0] == "fork" and row[-1] for row in RESULT["start_background"])
save("background_blocked", not (EVENTS or wire or nonstream))
assert refused(turn("resume_background", ["--resume", background_id]))
save(
    "release_gate",
    RESULT["profile_isolation"]
    and RESULT["fork_blocked"]
    and RESULT["branch_blocked"]
    and RESULT["background_blocked"],
)
left.shutdown()
right.shutdown()
assert RESULT["release_gate"] and RESULT["inherited_context_observed"]
