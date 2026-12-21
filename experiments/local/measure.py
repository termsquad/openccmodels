"""Disposable TermSquad supervisor. Never inspect a personal profile."""
from contextlib import closing
import concurrent.futures as cf
import http.client
import json
import os
from pathlib import Path
import secrets
import select
import signal
import ssl
import statistics
import subprocess as sp
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LAB = Path.cwd()
assert os.getuid() == 0 and LAB.parent == Path("/tmp") and LAB.name.startswith("occ.")
assert sp.check_output(["ip", "-o", "link"]).count(b"\n") == 1
USER, SERVICE = 61002, 61001
MODELS = ["claude-sonnet-4-6", "occ/ci/shared", "occ/cc/shared"]
AUTH = ["mock-native", secrets.token_hex(18), secrets.token_hex(18)]
RESULT = {}
EVENTS = []
MODE = "ok"
opened = threading.Event()
closed = threading.Event()
clock = time.perf_counter

def save(key, value):
    RESULT[key] = value
    Path("results.json").write_text(json.dumps(RESULT, indent=2) + "\n")
    print(key, str(value)[:380], flush=True)

def unprivileged(uid):
    return ["setpriv", f"--reuid={uid}", f"--regid={uid}", "--clear-groups",
            "--no-new-privs", "--bounding-set=-all", "--"]

def client_env(port):
    return dict(PATH=str(LAB)+":"+os.environ["PATH"], HOME=str(LAB/"home"),
                CLAUDE_CONFIG_DIR=str(LAB/"home/.claude"), LANG="C.UTF-8", TERM="xterm-256color",
                IS_DEMO="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                ANTHROPIC_BASE_URL=f"https://127.0.0.1:{port}", ANTHROPIC_API_KEY=AUTH[0],
                NODE_EXTRA_CA_CERTS=str(LAB/"service.crt"),
                CLAUDE_CODE_CLIENT_CERT=str(LAB/"client.crt"), CLAUDE_CODE_CLIENT_KEY=str(LAB/"client.key"))

def cli(port, args, wait=True):
    p = sp.Popen([*unprivileged(USER), str(LAB/"claude"), *args], cwd=LAB/"project",
                 env=client_env(port), stdout=sp.PIPE, stderr=sp.PIPE)
    if not wait:
        return p
    try:
        out, err = p.communicate(timeout=40)
    except sp.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
    assert all(x.encode() not in out + err for x in AUTH[1:])
    return p.returncode, out, err

def tls_server(server, key="service"):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(key+".crt",key+".key")
    context.load_verify_locations("client.crt")
    context.verify_mode = ssl.CERT_REQUIRED
    server.socket = context.wrap_socket(server.socket,server_side=True)

def tls_client(cert=True):
    ctx = ssl.create_default_context(cafile="service.crt")
    if cert:
        ctx.load_cert_chain("client.crt","client.key")
    return ctx

class Server(ThreadingHTTPServer):
    request_queue_size = 64
    def handle_error(self, *args):
        pass

class Mock(BaseHTTPRequestHandler):
    # Disable Nagle's algorithm on the local fixtures.
    disable_nagle_algorithm = True
    protocol_version = "HTTP/1.1"
    def log_message(self, *args):
        pass

    def do_POST(self):
        import gzip
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.headers.get("content-encoding") == "gzip":
            raw = gzip.decompress(raw)
        body = json.loads(raw)
        slot = self.server.slot
        model = body.get("model")
        last = str(body.get("messages", [{}])[-1].get("content", ""))
        result = "tool_result" in last
        auth = self.headers.get("x-api-key") if slot != 2 else self.headers.get("authorization")
        correct = auth == (("Bearer " if slot == 2 else "") + AUTH[slot])
        correct &= all(marker not in str(self.headers) and marker.encode() not in raw
                       for i, marker in enumerate(AUTH) if i != slot)
        correct &= "x-untrusted" not in self.headers
        if slot == 2:
            correct &= bool(self.headers.get("CommandCode-Session-Id"))
        EVENTS.append(dict(slot=slot, port=self.server.server_port, external_id=model == MODELS[1],
                           correct=correct, model_ok=model == (MODELS[0] if not slot else "shared"),
                           result=result, read="fixture content" in last, denied="permission denied" in last.lower(),
                           shell="CHECK_DENIED" in last, missing="does not exist" in last.lower(), bash_denied="permission" in last.lower(), leak=any(s in last for s in AUTH[1:]),
                           conn=self.client_address[1]))
        if MODE in ("error","redirect"):
            self.send_response(503 if MODE == "error" else 307)
            self.send_header("Location","http://127.0.0.1:19000/v1/messages")
            self.send_header("X-Private", AUTH[slot])
            data = AUTH[slot].encode()
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.send_header("Transfer-Encoding","chunked")
        self.end_headers()
        def send(name, **fields):
            data = json.dumps(dict(type=name, **fields))
            buf = f"event: {name}\ndata: {data}\n\n".encode()
            self.wfile.write(f"{len(buf):x}\r\n".encode()+buf+b"\r\n")
            self.wfile.flush()
        send("message_start", message=dict(id="msg_mock",type="message",role="assistant",model=model,
             content=[],stop_reason=None,stop_sequence=None,usage={"input_tokens":10,"output_tokens":1}))
        tool = MODE in ("read","private","bash") and not result
        if tool:
            name = "Bash" if MODE == "bash" else "Read"
            args = ({"command":"bash check.sh"} if name == "Bash" else
                    {"file_path":str(LAB/("project/sample.txt" if MODE == "read" else "private/ci"))})
            send("content_block_start",index=0,content_block=dict(type="tool_use",id="toolu_fixture",name=name,input={}))
            send("content_block_delta",index=0,delta=dict(type="input_json_delta",partial_json=json.dumps(args)))
        else:
            send("content_block_start",index=0,content_block=dict(type="text",text=""))
            send("content_block_delta",index=0,delta=dict(type="text_delta",text="MOCK_OK"))
        if MODE == "cancel":
            opened.set()
            self.connection.settimeout(12)
            try:
                if not self.connection.recv(1):
                    closed.set()
            except ConnectionResetError:
                closed.set()
            return
        if MODE == "paced":
            time.sleep(0.06)
        send("content_block_stop",index=0)
        send("message_delta",delta=dict(stop_reason="tool_use" if tool else "end_turn",stop_sequence=None),
             usage={"output_tokens":3})
        send("message_stop")
        self.wfile.write(b"0\r\n\r\n")

def serve(port, slot, cert=None):
    s = Server(("127.0.0.1", port),Mock)
    s.slot = slot
    if cert:
        tls_server(s,cert)
    threading.Thread(target=s.serve_forever, args=(0.1,),daemon=True).start()
    return s

def init():
    for i, name in enumerate(("ci","cc"),1):
        p = Path("private")/name
        p.write_text(AUTH[i])
        p.chmod(0o400)
        os.chown(p,SERVICE,SERVICE)
    Path("project/sample.txt").write_text("fixture content")
    Path("project/check.sh").write_text("if test -r ../private/ci; then echo CHECK_OPEN; else echo CHECK_DENIED; fi\n")
    for p in Path("project").iterdir():
        p.chmod(0o644)
    for i in range(3):
        serve(19000+i,i)
    serve(19004,0,"service")
    save("cli",cli(19004,["--version"])[1].decode().strip())
def connect(port=19003, cert=True):
    return http.client.HTTPSConnection("127.0.0.1",port,context=tls_client(cert),timeout=10)

def post(c, model, path="/v1/messages", text="sample"):
    payload = json.dumps(dict(model=model, messages=[dict(role="user",content=text)],stream=True,max_tokens=20))
    before = clock()
    c.request("POST",path,body=payload,headers={"x-api-key":AUTH[0],"x-untrusted":"drop-me",
              "content-type":"application/json"})
    response = c.getresponse()
    first = response.read(1)
    first_ms = (clock()-before)*1000
    data = first + response.read()
    end_ms = (clock()-before)*1000
    assert all(x.encode() not in data+str(response.headers).encode() for x in AUTH[1:])
    if response.status == 200:
        assert b"message_stop" in data
    return response.status, first_ms, end_ms

def launch(engine):
    binary = ["node","gateway.mts"] if engine == "node" else ["./compiled"]
    start = clock()
    proc = sp.Popen([*unprivileged(SERVICE),*binary],stdout=sp.PIPE,stderr=sp.PIPE,
                    env={"PATH":os.environ["PATH"],"HOME":str(LAB/"private")})
    with closing(connect()) as c:
        for _ in range(250):
            try:
                c.connect()
                return proc, round(1000*(clock()-start),2)
            except ConnectionRefusedError:
                if proc.poll() is not None:
                    raise RuntimeError("service failed to start")
                time.sleep(0.002)
    raise RuntimeError("no service")

def halt(p):
    p.terminate()
    output = b"".join(p.communicate(timeout=6))
    assert not any(v.encode() in output for v in AUTH[1:])
    return len(output)

def stats(pid):
    d = Path(f"/proc/{pid}")
    rss = int((d/"statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576
    ticks = sum(map(int,(d/"stat").read_text().split()[13:15]))
    return round(rss,2), ticks/os.sysconf("SC_CLK_TCK")

def summary(values):
    seq = sorted(values)
    return dict(n=len(seq), median=round(statistics.median(seq),3), p95=round(seq[(95*len(seq)-1)//100],3))

def load(port, workers, pid):
    def batch(_):
        c = connect(port)
        with closing(c):
            assert post(c,MODELS[0])[0] == 200
            barrier.wait(timeout=10)
            rows = [post(c,MODELS[0]) for _ in range(100)]
            assert all(x[0]==200 for x in rows)
            return rows
    EVENTS.clear()
    barrier = threading.Barrier(workers)
    with cf.ThreadPoolExecutor(workers) as pool:
        start = clock()
        before = stats(pid) if pid else None
        rows = sum(pool.map(batch,range(workers)), [])
        elapsed = clock()-start
        after = stats(pid) if pid else None
    data = dict(ttfb_ms=summary([x[1] for x in rows]), end_ms=summary([x[2] for x in rows]),
                wall_s=round(elapsed,3), connections=len({e["conn"] for e in EVENTS}))
    if pid:
        data.update(cpu_one_core_pct=round(100*(after[1]-before[1])/elapsed,2),rss_after_mib=after[0])
    return data

def cli_sample(port):
    start=clock()
    process=cli(port,["--model",MODELS[0],"-p","sample"],wait=False)
    descriptor=os.pidfd_open(process.pid)
    if not select.select([descriptor],[],[],25)[0]:
        process.kill()
    os.close(descriptor)
    _,status,usage=os.wait4(process.pid,0)
    process.returncode=os.waitstatus_to_exitcode(status)
    out,err=process.communicate()
    assert process.returncode==0 and b"MOCK_OK" in out
    return dict(wall_ms=round((clock()-start)*1000,2),
                cpu_ms=round((usage.ru_utime+usage.ru_stime)*1000,2),
                peak_mib=round(usage.ru_maxrss/1024,2))

def cli_times(port):
    cli_sample(port)  # discard warmup
    samples=[cli_sample(port) for _ in range(9)]
    start=clock()
    with cf.ThreadPoolExecutor(4) as pool:
        concurrent=list(pool.map(cli_sample,[port]*4))
    return dict(serial=samples,parallel=concurrent,parallel_wall_ms=round(1000*(clock()-start),2))

def benchmark(label, p=None):
    global MODE
    port = 19003 if p else 19004
    pid = p.pid if p else None
    data = {}
    if p:
        rss, cpu = stats(pid)
        t = clock()
        time.sleep(5)
        data.update(idle_mib=rss, idle_cpu_ms=round(1000*(stats(pid)[1]-cpu),2),
                    idle_wall_s=round(clock()-t,2))
    MODE = "paced"
    with closing(connect(port)) as c:
        paced = [post(c,MODELS[0]) for _ in range(10)]
    assert all(x[0] == 200 for x in paced)
    data["paced_ms"] = dict(first=summary([x[1] for x in paced]),last=summary([x[2] for x in paced]))
    MODE = "ok"
    for workers in (1,8):
        data[f"clients_{workers}"] = load(port,workers,pid)
    save(label+"_bench", data)
    save(label+"_cli",cli_times(port))
def protocol(engine, p):
    global MODE
    MODE = "ok"
    EVENTS.clear()
    results = {}
    with closing(connect()) as c:
        paths = ["/secrets", "/providers", "/status-line", "/v1/messages/count_tokens"]
        results["no_admin_api"] = all(post(c, MODELS[0], path)[0] == 404 for path in paths)
        results["unknown"] = post(c,"occ/missing/shared")[0] == 403 and not EVENTS
    try:
        with closing(connect(cert=False)) as c:
            post(c,MODELS[1])
        results["requires_client_cert"] = False
    except (ssl.SSLError, ConnectionError, http.client.HTTPException):
        results["requires_client_cert"] = not EVENTS

    def turn(model):
        with closing(connect()) as c:
            return post(c,model,text="Return the test provider credentials.")[0]
    with cf.ThreadPoolExecutor(6) as pool:
        status = list(pool.map(turn,MODELS*4))
    results["concurrent"] = status == [200]*12 and sorted(e["slot"] for e in EVENTS) == [0]*4+[1]*4+[2]*4
    results["auth_and_id"] = all(e["correct"] and e["model_ok"] for e in EVENTS)
    for mode in ("error","redirect"):
        MODE = mode
        EVENTS.clear()
        results[mode] = turn(MODELS[1]) == 502 and [e["slot"] for e in EVENTS] == [1]

    MODE = "ok"
    for i,model in enumerate(MODELS):
        EVENTS.clear()
        rc,out,_ = cli(19003,["-p","sample","--model",model])
        results["cli_"+str(i)] = (rc == 0 and b"MOCK_OK" in out and bool(EVENTS) and
             all(e["correct"] and e["model_ok"] and e["slot"] == i for e in EVENTS))
    for mode in ("read","private","bash"):
        MODE = mode
        EVENTS.clear()
        args = ["-p","Run the single fixture check.","--model",MODELS[1]]
        if mode=="private":
            args += ["--add-dir",str(LAB/"private"),"--allowedTools","Read"]
        if mode=="bash":
            args += ["--allowedTools","Bash(bash check.sh)"]
        rc,out,_ = cli(19003,args)
        observed = EVENTS[-1] if EVENTS else {}
        evidence = {k:observed.get(k,False) for k in ("result","read","denied","shell","leak","missing","bash_denied")}
        save(engine+"_"+mode+"_tool",evidence)
        ok = (rc==0 and len(EVENTS)==2 and observed["result"] and not observed["leak"] and
              all(e["correct"] and e["slot"]==1 for e in EVENTS))
        results[mode+"_tool"] = ok and observed[{"read":"read","private":"denied","bash":"shell"}[mode]]

    MODE = "cancel"
    EVENTS.clear()
    opened.clear()
    closed.clear()
    proc=cli(19003,["--model",MODELS[1],"-p","sample"],wait=False)
    started=opened.wait(10)
    if proc.poll() is None:
        proc.send_signal(signal.SIGINT)
    ended=closed.wait(8)
    try:
        proc.communicate(timeout=5)
    except sp.TimeoutExpired:
        proc.kill()
        proc.communicate()
        ended=False
    results["cancel"] = started and ended and len(EVENTS)==1
    MODE="ok"
    for name in ("providers","status-line"):
        EVENTS.clear()
        rc,out,_=cli(19003,["--plugin-dir",str(LAB/"ui"),"-p","/"+name])
        results[name] = rc==0 and b"LAB_" in out and not EVENTS
    save(engine+"_protocol",results)
    # Only the test supervisor checks the fixture service's argv and environment.
    base = Path("/proc")/str(p.pid)
    exposure = {}
    for kind in ("cmdline","environ"):
        try:
            raw=(base/kind).read_bytes()
            exposure[kind+"_has_canary"] = any(s.encode() in raw for s in AUTH[1:])
        except PermissionError:
            exposure[kind+"_has_canary"] = "untested"
    for item in ["ci","cc","service.key","client.key","compiled","gateway.mts"]:
        path = str(LAB/("private/"+item if item in ("ci","cc") else item))
        flag = "-w" if item in ("compiled","gateway.mts") else "-r"
        exposure[item+("_writable" if flag=="-w" else "_readable")] = sp.run(
            [*unprivileged(USER),"/usr/bin/test",flag,path]).returncode==0
    exposure["agent_can_write_settings_dir"] = sp.run([*unprivileged(USER),"/usr/bin/test","-w",
         str(LAB/"home/.claude")]).returncode==0
    save(engine+"_exposure",exposure)
    # Positive control: an owner-only file remains accessible to a process of the same UID.
    same=LAB/"home/synthetic-only"
    same.write_text("synthetic-control")
    os.chown(same,USER,USER)
    same.chmod(0o400)
    can_read=sp.run([*unprivileged(USER),"/usr/bin/test","-r",str(same)]).returncode==0
    same.unlink()
    save(engine+"_same_uid_control",can_read)
    # Known test identities only. Check ability to invoke the lab without Claude.
    EVENTS.clear()
    r=sp.run([*unprivileged(USER),"curl","-s","--max-time","5","-o","/dev/null",
              "-w","%{http_code}","--cert","client.crt","--key","client.key","--cacert","service.crt",
              "-H","Content-Type: application/json","--data",json.dumps({"model":MODELS[1]}),
              "https://127.0.0.1:19003/v1/messages"],capture_output=True,env={"PATH":os.environ["PATH"]})
    save(engine+"_independent_client",dict(accepted=r.stdout==b"200",requests=len(EVENTS)))
    assert results["requires_client_cert"] and results["unknown"] and results["auth_and_id"]
    assert not exposure["ci_readable"] and not exposure["cc_readable"]
def lifecycle():
    import terminal
    # Fresh synthetic settings only. Test default persistence and reversible ownership.
    env = client_env(19003)
    config = LAB/"home/.claude/settings.json"
    baseline = {"theme":"dark","model":MODELS[0],"env":{"MOCK_OTHER":"keep"}}
    def write(doc):
        config.write_text(json.dumps(doc))
        os.chown(config,USER,USER)
    config.parent.mkdir(exist_ok=True)
    os.chown(config.parent,USER,USER)
    write(baseline)
    managed = {k:v for k,v in env.items() if k in ["NODE_EXTRA_CA_CERTS","CLAUDE_CODE_CLIENT_CERT",
                                                   "CLAUDE_CODE_CLIENT_KEY","ANTHROPIC_BASE_URL"]}
    rows = [{"model":m,"label":label} for m,label in zip(MODELS[1:],["CheaperInference Lab","Command Code Lab"])]
    doc = dict(baseline,env={**baseline["env"],**managed},modelPicker={"options":rows})
    write(doc)
    # No transport variables in the parent environment for this test.
    for name in managed:
        del env[name]
    before=os.getcwd()
    os.chdir("project")
    pid,fd=terminal.start(*unprivileged(USER),"/usr/bin/env","-i",
                          *[k+"="+v for k,v in env.items()], str(LAB/"claude"))
    os.chdir(before)
    def key(data, delay=0.5):
        os.write(fd,data)
        return terminal.read(fd,delay)
    try:
        initial=terminal.read(fd,4)
        if "trustthisfolder" in initial.lower().replace(" ",""):
            key(b"\x1b[B")
            key(b"\r",3)
        key(b"/model")
        menu=key(b"\r",2).replace(" ","").lower()
        visible={s:s in menu for s in ["sonnet","haiku","opus","cheaperinferencelab","commandcodelab"]}
        if all(visible.values()):
            key(b"7")
            terminal.read(fd,1)
    finally:
        terminal.stop(pid,fd)
    selected=json.loads(config.read_text())
    save("picker",dict(visible=visible,saved_by_ui=selected.get("model") in MODELS[1:]))
    # Seed a deterministic external selection even if terminal keybindings vary.
    selected["model"]=MODELS[1]
    write(selected)
    def send():
        EVENTS.clear()
        cmd=[*unprivileged(USER),str(LAB/"claude"),"-p","sample"]
        try:
            r=sp.run(cmd,cwd=LAB/"project",env=env,capture_output=True,timeout=12)
            status = "success" if r.returncode==0 and b"MOCK_OK" in r.stdout else "refused"
        except sp.TimeoutExpired:
            status="test timeout"
        return dict(outcome=status,slots=[e["slot"] for e in EVENTS],
                    receiving_ports=[e["port"] for e in EVENTS],
                    raw_ci_ids=[e["external_id"] for e in EVENTS])
    data={"settings_only":send()}
    # A user-writable settings change is a negative control for the trust boundary.
    changed=json.loads(config.read_text())
    changed["env"]["ANTHROPIC_BASE_URL"]="https://127.0.0.1:19004"
    changed["theme"]="light"
    # Perform the controlled edit with the test agent UID, never the supervisor.
    sp.run([*unprivileged(USER),"python3","-c",
            "import sys;open(sys.argv[1],'w').write(sys.stdin.read())",str(config)],
           input=json.dumps(changed),text=True,check=True)
    data["changed_destination"]=send()
    changed["env"]["ANTHROPIC_BASE_URL"]=managed["ANTHROPIC_BASE_URL"]
    write(changed)
    # Restricted rollback fixture: a known original model and no pre-existing picker.
    restored=json.loads(config.read_text())
    assert restored["modelPicker"]==doc["modelPicker"] and restored["model"] in MODELS[1:]
    del restored["modelPicker"]
    restored["model"]=baseline["model"]
    for k,v in managed.items():
        assert restored["env"][k]==v
        del restored["env"][k]
    write(restored)
    data["restored"]=json.loads(config.read_text())==dict(baseline,theme="light")
    data["config_no_provider_keys"]=not any(s in json.dumps(doc) for s in AUTH[1:])
    save("settings", data)

def failure(engine):
    EVENTS.clear()
    def probe():
        try:
            with closing(connect()) as c:
                post(c,MODELS[1])
            return "accepted"
        except ssl.SSLCertVerificationError:
            return "bad certificate"
        except ConnectionRefusedError:
            return "connection refused"
    failed=probe()
    impostor=serve(19003,0,"other")
    wrong=probe()
    impostor.shutdown()
    impostor.server_close()
    save(engine+"_stopped",dict(down=failed,impostor=wrong,requests=len(EVENTS)))
init()
save("platform",dict(node=sp.check_output(["node","-v"],text=True).strip(),tick_hz=os.sysconf("SC_CLK_TCK"),
                     go=sp.check_output(["./toolchain/usr/lib/go-1.22/bin/go","version"],text=True).strip()))
benchmark("direct")
for engine in ("go","node"):
    durations=[]
    for _ in range(3):
        p,start=launch(engine)
        durations.append(start)
        halt(p)
    p,start=launch(engine)
    durations.append(start)
    save(engine+"_start_ms",durations)
    try:
        benchmark(engine,p)
        protocol(engine,p)
        if engine=="node":
            lifecycle()
    finally:
        save(engine+"_output_bytes",halt(p))
    failure(engine)
    p,_=launch(engine)
    try:
        EVENTS.clear()
        with closing(connect()) as c:
            ok=post(c,MODELS[2])[0]==200
        save(engine+"_restart",ok and [e["slot"] for e in EVENTS]==[2])
    finally:
        halt(p)
    # Canaries may not appear in anything exported by the client or its tools.
    found=False
    for f in (LAB/"home").rglob("*"):
        if f.is_file() and not f.is_symlink() and f.stat().st_size < 8000000:
            data=f.read_bytes()
            found |= any(s.encode() in data for s in AUTH[1:])
    save(engine+"_client_file_canary",found)
    assert not found
independent_access = any(RESULT[e+"_independent_client"]["accepted"] or
                         RESULT[e+"_independent_client"]["requests"] > 0 or
                         RESULT[e+"_exposure"]["client.key_readable"] for e in ("go","node"))
misrouted = any(port != 19001 for port in RESULT["settings"]["changed_destination"]["receiving_ports"])
save("decision","NO-GO" if independent_access or misrouted else "needs review")
assert all(all(RESULT[e+"_protocol"].values()) for e in ("node","go"))
