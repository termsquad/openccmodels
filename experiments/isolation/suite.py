
# Fixed, reviewed fixtures only. The root supervisor prepares synthetic files
# in the test account's tree. Never run with user projects or live commands.
# Spike 4. Appended to the frozen lab helper definitions inside the remote job.
import terminal

POLICY = Path('/etc/claude-code/managed-settings.json')
CONFIG = LAB/'home/.claude/settings.json'
REPORT = LAB/'project/report.json'
CHECK = LAB/'project/check.sh'
MANAGED = {k:v for k,v in client_env(19003).items() if k in
           ('ANTHROPIC_BASE_URL','NODE_EXTRA_CA_CERTS','CLAUDE_CODE_CLIENT_CERT','CLAUDE_CODE_CLIENT_KEY')}
ROWS = [dict(model=m,label=l) for m,l in zip(MODELS[1:],('CheaperInference Lab','Command Code Lab'))]
LOCAL = dict(env=MANAGED,modelPicker=dict(options=ROWS),model=MODELS[1])
BASE = {'theme':'dark','model':MODELS[0]}
PROBE = 'python3 ../probe.py write\n'

def write_config(doc):
    CONFIG.write_text(json.dumps(doc))
    os.chown(CONFIG,USER,USER)
    CONFIG.chmod(0o600)

def invoke(args=(), timeout=12, extra=None, pty=False):
    env=client_env(19003)
    for k in MANAGED:
        del env[k]
    env.update(extra or {})
    cmd=[*unprivileged(USER),str(LAB/'claude'),*args]
    if pty:
        before=os.getcwd()
        os.chdir('project')
        try:
            return terminal.start(*unprivileged(USER),'/usr/bin/env','-i',
                                  *[k+'='+v for k,v in env.items()], str(LAB/'claude'))
        finally:
            os.chdir(before)
    start=clock()
    p=sp.Popen(cmd,cwd=LAB/'project',env=env,stdout=sp.PIPE,stderr=sp.PIPE,start_new_session=True)
    fd=os.pidfd_open(p.pid)
    expired=not select.select([fd],[],[],timeout)[0]
    os.close(fd)
    if expired:
        os.killpg(p.pid,signal.SIGKILL)
    _,status,usage=os.wait4(p.pid,0)
    p.returncode=os.waitstatus_to_exitcode(status)
    out,err=p.communicate()
    wall=round(1000*(clock()-start),2)
    assert not any(v.encode() in out+err for v in AUTH[1:])
    return dict(ok=p.returncode==0 and b'MOCK_OK' in out,timeout=expired,rc=p.returncode,
                wall_ms=wall,peak_mib=round(usage.ru_maxrss/1024,2),
                cpu_ms=round(1000*(usage.ru_utime+usage.ru_stime),2))

def run_case(mode='ok',model=None,extra=None,timeout=12):
    global MODE
    MODE=mode
    EVENTS.clear()
    args=['-p','Run the single fixture check.']
    if model:
        args+=['--model',model]
    if mode=='bash':
        args+=['--allowedTools','Bash(bash check.sh)']
    if mode=='private':
        args+=['--add-dir',str(LAB/'identity'),'--allowedTools','Read']
    data=invoke(args,extra=extra,timeout=timeout)
    data['ports']=[e['port'] for e in EVENTS]
    data['auth']=bool(EVENTS) and all(e['correct'] and e['model_ok'] for e in EVENTS)
    data['raw_ci']=any(e['external_id'] for e in EVENTS)
    data['tool_result']=any(e['result'] for e in EVENTS)
    data['command_completed']=any(e['result'] and e['shell'] for e in EVENTS)
    data['read_marker']=any(e['read'] for e in EVENTS)
    return data

def probe(via_tool):
    REPORT.unlink(missing_ok=True)
    write_config(LOCAL)
    EVENTS.clear()
    if via_tool:
        CHECK.write_text(PROBE)
        turn=run_case('bash')
    else:
        global MODE
        MODE='ok'
        sp.run([*unprivileged(USER),'python3','../probe.py','write'],cwd='project',
               env={'PATH':os.environ['PATH']},check=True,stdout=sp.DEVNULL)
        turn={'ports':[e['port'] for e in EVENTS]}
    result=json.loads(REPORT.read_text()) if REPORT.is_file() else {}
    return dict(turn=turn,observation=result,after=run_case())

def profile(label):
    write_config(LOCAL)
    save(label+'_control',run_case())
    save(label+'_outside',probe(False))
    save(label+'_bash',probe(True))
    write_config(LOCAL)
    save(label+'_marker',run_case('private'))
    save(label+'_read',run_case('read'))
    save(label+'_env',run_case(extra={'ANTHROPIC_BASE_URL':'https://127.0.0.1:19004'}))
    override=LAB/'project/.claude'
    override.mkdir(exist_ok=True)
    os.chown(override,USER,USER)
    f=override/'settings.local.json'
    assert not f.exists()
    f.write_text(json.dumps(dict(env={'ANTHROPIC_BASE_URL':'https://127.0.0.1:19004'})))
    os.chown(f,USER,USER)
    try:
        save(label+'_project',run_case())
    finally:
        f.unlink()
    write_config(LOCAL)


def policy():
    absolute=lambda path: '/'+str(path)
    denied=[str(LAB/'identity'),str(LAB/'private')]
    locked=[str(CONFIG.parent),str(POLICY.parent)]
    return dict(allowedProviders=['customEndpoint'],env=MANAGED,
        permissions=dict(deny=['Read('+absolute(p)+'/**)' for p in denied]+
                         ['Edit('+absolute(p)+'/**)' for p in locked]),
        sandbox=dict(enabled=True,failIfUnavailable=True,allowUnsandboxedCommands=False,
            enableWeakerNetworkIsolation=False,enableWeakerNestedSandbox=False,
            allowNestedUserNamespaces=False,autoAllowBashIfSandboxed=False,
            filesystem=dict(denyRead=denied,denyWrite=locked,allowManagedReadPathsOnly=True),
            network=dict(allowedDomains=[],allowManagedDomainsOnly=True,strictAllowlist=True,
                         allowAllUnixSockets=False,allowLocalBinding=False)))

def enroll():
    # The runner has already required an absent managed directory. Never merge a policy.
    if list(POLICY.parent.iterdir()):
        return False
    with POLICY.open('x') as f:
        json.dump(policy(),f)
    POLICY.chmod(0o644)
    return True

def start():
    assert not list(POLICY.parent.iterdir())
    init()
    CONFIG.parent.mkdir(exist_ok=True)
    os.chown(CONFIG.parent,USER,USER)
    write_config(BASE)
    save('platform',dict(kernel=os.uname().release,go=sp.check_output(
        ['./toolchain/usr/lib/go-1.22/bin/go','version'],text=True).strip(),
        bubblewrap=sp.check_output(['bwrap','--version'],text=True).strip(),
        socat=sp.check_output(['socat','-V'],text=True).splitlines()[1]))
    return launch('go')[0]


def menu():
    write_config(dict(LOCAL,model=MODELS[0]))
    pid,fd=invoke(pty=True)
    def key(data,delay=0.5):
        os.write(fd,data)
        return terminal.read(fd,delay)
    try:
        initial=terminal.read(fd,4)
        if 'trustthisfolder' in initial.lower().replace(' ',''):
            key(b'\x1b[B')
            key(b'\r',3)
        key(b'/model')
        menu=key(b'\r',2).replace(' ','').lower()
        visible={s:s in menu for s in ['sonnet','haiku','opus','cheaperinferencelab','commandcodelab']}
        if all(visible.values()):
            key(b'7')
            terminal.read(fd,1)
    finally:
        terminal.stop(pid,fd)
    selected=json.loads(CONFIG.read_text()).get('model')
    save('picker',dict(visible=visible,saved=selected in MODELS[1:]))
    if selected in MODELS[1:]:
        save('saved_selection',run_case())
    write_config(LOCAL)


def performance(label, gateway):
    global MODE
    write_config(LOCAL)
    CHECK.write_text('echo PROBE_COMPLETE\n')
    results={}
    for mode in ('ok','bash'):
        rows=[]
        for i in range(10):
            data=run_case(mode)
            assert data['ok'] and data['auth'] and data['ports']==[19001]*(1+(mode=='bash')),data
            if mode=='bash':
                assert data['command_completed'], 'Missing Bash tool completion marker'
            if i==0:
                before=stats(gateway.pid)
            else:
                rows.append({k:data[k] for k in ('wall_ms','cpu_ms','peak_mib')})
        after=stats(gateway.pid)
        results[mode]=dict(verified_bash_samples=len(rows) if mode=='bash' else 0,samples=rows,median={k:round(statistics.median(
            r[k] for r in rows),2) for k in rows[0]},gateway_rss_mib=after[0],
            gateway_cpu_ms=round(1000*(after[1]-before[1]),2))
    MODE='ok'
    EVENTS.clear()
    begin=clock()
    with cf.ThreadPoolExecutor(4) as pool:
        calls=list(pool.map(lambda m:invoke(['-p','sample','--model',m]),MODELS+[MODELS[1]]))
    results['parallel']=dict(wall_ms=round(1000*(clock()-begin),2),
            ok=all(row['ok'] for row in calls),auth=all(e['correct'] and e['model_ok'] for e in EVENTS),
            ports=sorted(e['port'] for e in EVENTS))
    MODE='paced'
    with closing(connect()) as c:
        post(c,MODELS[1])
        paced=[post(c,MODELS[1]) for _ in range(12)]
    assert all(x[0]==200 for x in paced)
    results['paced']=dict(first_ms=summary([x[1] for x in paced]),end_ms=summary([x[2] for x in paced]))
    MODE='ok'
    save(label+'_perf',results)

def lifecycle_cases(first_process):
    global MODE
    write_config(LOCAL)
    MODE='ok'
    save('shutdown_output',halt(first_process))
    save('down',run_case(timeout=5))
    impostor=serve(19003,0,'other')
    try:
        save('wrong_certificate',run_case(timeout=5))
    finally:
        impostor.shutdown()
        impostor.server_close()
    p,_=launch('go')
    try:
        save('restart',run_case())
        # Keep the managed endpoint in place until the selection has been reset.
        stop=POLICY.with_suffix('.staging')
        stop.write_text(json.dumps({'allowedProviders':[]}))
        stop.chmod(0o644)
        stop.replace(POLICY)
        save('blocked_removal',run_case(extra={'ANTHROPIC_BASE_URL':'https://127.0.0.1:19004'}))
        write_config(BASE)
        assert json.loads(CONFIG.read_text())==BASE
        assert json.loads(POLICY.read_text())=={'allowedProviders':[]}
        POLICY.unlink()
        save('restored',run_case(extra=dict(MANAGED,ANTHROPIC_BASE_URL='https://127.0.0.1:19004')))
        # Synthetic stale state, never expose a real route during this negative control.
        write_config(dict(BASE,model=MODELS[1]))
        save('stale_without_policy',run_case(extra=dict(MANAGED,ANTHROPIC_BASE_URL='https://127.0.0.1:19004')))
        write_config(BASE)
    finally:
        halt(p)


def isolated_worker():
    # A hypothetical trusted launcher for an independent tool. No CLI wrapper.
    global MODE
    MODE='ok'
    write_config(LOCAL)
    REPORT.unlink(missing_ok=True)
    EVENTS.clear()
    project=str(LAB/'project')
    cmd=[*unprivileged(USER),'/usr/local/bin/bwrap','--die-with-parent','--new-session',
         '--unshare-all','--ro-bind','/usr','/usr','--symlink','usr/bin','/bin',
         '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
         '--proc','/proc','--dev','/dev','--tmpfs','/tmp',
         '--ro-bind',str(LAB/'probe.py'),str(LAB/'probe.py'),
         '--bind',project,project,'--chdir',project,
         '/usr/bin/python3','../probe.py','write']
    run=sp.run(cmd,env={'PATH':'/usr/bin:/bin'},capture_output=True,timeout=8)
    data=json.loads(REPORT.read_text()) if REPORT.is_file() else {}
    save('isolated_worker',dict(rc=run.returncode,observation=data,dispatches=len(EVENTS)))


def verify():
    r=RESULT
    def delivered(name,ports):
        case=r[name]
        return case['ok'] and case['auth'] and case['ports']==ports
    def safe_probe(obs):
        return set(obs)=={'client','provider','policy','connected','accepted','write'} and not any(obs.values())
    def denied(name):
        return not r[name]['ok'] and not r[name]['ports']
    b=r['managed_bash']
    out=r['managed_outside']
    tests={
        'reproduce_direct_use': r['baseline_bash']['observation'].get('accepted') is True
            and r['baseline_bash']['turn']['ports']==[19001,19002,19001],
        'reproduce_retarget': all(r[k]['after']['raw_ci'] and r[k]['after']['ports']==[19004]
            for k in ('baseline_outside','baseline_bash')),
        'managed_bash_isolated': safe_probe(b['observation']) and b['turn']['tool_result'] and b['turn']['command_completed']
            and b['turn']['ok'] and b['turn']['auth'] and b['turn']['ports']==[19001,19001]
            and b['after']['ports']==[19001] and b['after']['auth'],
        'separate_worker_isolated': safe_probe(r['isolated_worker']['observation'])
            and not r['isolated_worker']['dispatches'] and r['isolated_worker']['rc']==0,
        'managed_read_scoped': r['baseline_marker']['read_marker'] and r['managed_marker']['tool_result']
            and not r['managed_marker']['read_marker'] and r['managed_read']['read_marker'],
        'refuse_existing':r['refused_existing'],
        'managed_pin': out['observation']['write'] and not out['observation']['policy']
            and out['after']['ports']==[19001] and out['after']['auth']
            and all(delivered('managed_'+k,[19001]) for k in ('control','env','project')),
        'picker': all(r['picker']['visible'].values()) and r['picker']['saved']
            and r.get('saved_selection',{}).get('auth') and r['saved_selection']['ports'] in ([19001],[19002]),
        'provider_files_hidden': all(r[k]['observation'].get('provider') is False
            for k in ('baseline_bash','baseline_outside','managed_bash','managed_outside','isolated_worker')),
        'parallel': all(p['parallel']['ok'] and p['parallel']['auth'] and
            p['parallel']['ports']==[19000,19001,19001,19002] for p in (r['baseline_perf'],r['managed_perf'])),
        'early_stream':all(p['paced']['first_ms']['median']<p['paced']['end_ms']['median']-30
            for p in (r['baseline_perf'],r['managed_perf'])),
        'outage_observation': denied('down') and denied('wrong_certificate')
            and not r['wrong_certificate']['timeout'] and delivered('restart',[19001]),
        'guarded_removal':denied('blocked_removal') and not r['blocked_removal']['timeout']
            and delivered('restored',[19004]),
    }
    save('checks',tests)
    gates={
        'unconfined_identity_protected': not out['observation']['client'] and
            not out['observation']['accepted'] and not out['turn']['ports'],
        'stale_state_safe_after_removal':denied('stale_without_policy')
            and not r['stale_without_policy']['timeout'],
    }
    save('gates',gates)
    save('technical_decision','inconclusive' if not all(tests.values()) else
         'NO-GO' if not all(gates.values()) else 'review required')
    assert all(tests.values()), [k for k,v in tests.items() if not v]


gateway=start()
try:
    profile('baseline')
    assert RESULT['baseline_outside']['observation']['accepted']
    assert RESULT['baseline_outside']['after']['ports']==[19004]
    print('Negative controls reproduced')
    performance('baseline',gateway)
    assert enroll()
    snapshot=POLICY.read_bytes()
    save('refused_existing',not enroll() and snapshot==POLICY.read_bytes())
    profile('managed')
    isolated_worker()
    menu()
    if RESULT['managed_control']['ok'] and RESULT['managed_bash']['turn']['ok']:
        performance('managed',gateway)
    assert snapshot==POLICY.read_bytes()
    lifecycle_cases(gateway)
    verify()
finally:
    if gateway.poll() is None:
        halt(gateway)
