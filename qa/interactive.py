# Appended to the reviewed synthetic fixture inside a clean guest only.
import re
expected_ci = 'shared'
consent = os.getenv('CASE') == 'unsigned'
unsigned = consent or os.getenv('CASE') == 'declined'
return_hits = []
def catalog(self):
    slot=self.server.slot
    key=self.headers.get('x-api-key') if slot==1 else self.headers.get('authorization')
    assert key==('Bearer ' if slot==2 else '')+AUTH[slot]
    assert self.path==('/v1/models?type=text&streaming=true' if slot==1 else '/provider/v1/models')
    capabilities = dict(type='text', features=['tool-use']) if slot == 1 else dict(tools=True)
    ids = ['shared']
    if slot == 1 and os.environ.get('CASE') == 'pair':
        ids += ['lab-coder', 'lab-reasoner', 'shared']
    models = [dict(id=m,supported_endpoints=['/v1/messages'],**capabilities) for m in ids]
    if slot == 1:
        models.append(dict(id='incompatible',type='text',supported_endpoints=['/v1/messages'],features=[]))
    data=json.dumps(dict(data=models)).encode()
    self.send_response(200)
    self.send_header('Content-Length',str(len(data)))
    self.end_headers()
    self.wfile.write(data)
Mock.do_GET=catalog
nonstream=[]
streaming_post=Mock.do_POST
def messages(self):
    if self.server.slot == 1 and self.path == '/v1/messages':
        assert self.headers.get('x-ci-model-lock') == '1'
        assert not self.headers.get('authorization') and not self.headers.get('anthropic-beta')
    # The native model validator also makes non-streaming requests.
    size=int(self.headers.get('content-length',0))
    data=self.rfile.read(size)
    body=json.loads(data)
    if unsigned and 'TURN_MARKER_2' in str(body):
        return_hits.append(dict(slot=self.server.slot,prior=all(k in str(body) for k in ('TURN_MARKER_0','TURN_MARKER_1','MOCK_OK')),
                                clean='Synthetic fixture' not in str(body),stream=body.get('stream',False)))
    if unsigned and self.server.slot==1 and body.get('stream') and 'TURN_MARKER_1' in str(body):
        frames=[
          dict(type='message_start',message=dict(id='msg_unsigned',type='message',role='assistant',model=body['model'],content=[],stop_reason=None,stop_sequence=None,usage=dict(input_tokens=10,output_tokens=1))),
          dict(type='content_block_start',index=0,content_block=dict(type='thinking',thinking='')),
          dict(type='content_block_delta',index=0,delta=dict(type='thinking_delta',thinking='Synthetic fixture')),
          dict(type='content_block_stop',index=0),
          dict(type='content_block_start',index=1,content_block=dict(type='text',text='')),
          dict(type='content_block_delta',index=1,delta=dict(type='text_delta',text='MOCK_OK')),
          dict(type='content_block_stop',index=1),
          dict(type='message_delta',delta=dict(stop_reason='end_turn',stop_sequence=None),usage=dict(output_tokens=9)),
          dict(type='message_stop')]
        stream=''.join('event: '+f['type']+'\ndata: '+json.dumps(f)+'\n\n' for f in frames).encode()
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.send_header('Content-Length',str(len(stream)))
        self.end_headers()
        self.wfile.write(stream)
        return
    if body.get('stream'):
        original=self.rfile
        self.rfile=__import__('io').BytesIO(data)
        try:
            streaming_post(self)
        finally:
            self.rfile=original
        return
    nonstream.append(self.server.server_port)
    if self.server.slot!=0 or self.headers.get('x-api-key')!=AUTH[0]:
        self.send_error(403)
        return
    payload=json.dumps(dict(id='msg_test',model=body.get('model'),type='message',role='assistant',
        content=[dict(type='text',text='MOCK_OK')],stop_reason='end_turn',stop_sequence=None,
        input_tokens=10,usage=dict(input_tokens=10,output_tokens=3))).encode()
    self.send_response(200)
    self.send_header('Content-Type','application/json')
    self.send_header('Content-Length',str(len(payload)))
    self.end_headers()
    self.wfile.write(payload)
Mock.do_POST=messages
init()
CONFIG.parent.mkdir(exist_ok=True)
os.chown(CONFIG.parent,USER,USER)
# A separate synthetic default profile. The installer must never update it.
default_config=CONFIG
native_helper=LAB/'native-fixture-id'
native_helper.write_text('#!/bin/sh\nprintf %s mock-native\n')
native_helper.chmod(0o755)
write_config(dict(BASE,language='English',apiKeyHelper=str(native_helper)))
def snapshot_default():
    files=list(default_config.parent.rglob('*'))+[LAB/'home/.claude.json']
    return {str(p):p.read_bytes() for p in files if p.is_file()}
untouched=snapshot_default()
CONFIG=LAB/'home/.local/share/openccmodels-claude/settings.json'
# Neither setup nor the launcher inherits a preselected Claude profile.
profile_client_env=client_env
def client_env(port):
    values=profile_client_env(port)
    values.pop('CLAUDE_CONFIG_DIR',None)
    return values
app=LAB/'home/.local/share/openccmodels'
env=client_env(19003)
for k in MANAGED:env.pop(k)
env.pop('ANTHROPIC_API_KEY')
def admin(command,steps):
    argv=['occ'] if command=='occ' else ['npx','--offline','openccmodels',command]
    pid,fd=terminal.start(*unprivileged(USER),'/usr/bin/env','-i',*[k+'='+v for k,v in env.items()],*argv)
    try:
        for needle,answer in steps:
            out=''
            for _ in range(90):
                out+=terminal.read(fd,.13)
                if needle in out:break
            if any(v in out for v in AUTH[1:]):
                print('Echo detected before',needle,re.sub('[0-9a-f]{24,}','[redacted]',out)[-320:])
                raise AssertionError('unsafe terminal')
            if needle not in out:
                print('Expected',needle,'received',out[-350:])
                raise AssertionError('missing prompt')
            if command == 'occ' and needle == prompt:
                assert 'Native subscription' not in out
            os.write(fd,answer.encode()+b'\r')
        out=terminal.read(fd,2)
        assert not any(v in out for v in AUTH[1:])

        return out
    finally:
        terminal.stop(pid,fd)
prompt='Provider number or name'
skip=[('omit unsigned reasoning',''),(prompt,'')]
pair = unsigned or os.environ.get('CASE') == 'pair'
occ=LAB/'home/.local/bin/occ'
shim=LAB/'home/.local/bin/claude'
binary=LAB/'claude'
import hashlib
def original_hash():
    return hashlib.sha256(binary.read_bytes()).digest()
digest=original_hash()
assert not CONFIG.parent.exists()
original={}
shim.parent.mkdir(parents=True,exist_ok=True)
os.chown(shim.parent.parent,USER,USER)
os.chown(shim.parent,USER,USER)
shim.write_text('existing executable')
os.chown(shim,USER,USER)
assert 'Existing claude' in admin('setup',[]) and shim.read_text()=='existing executable'
assert not app.exists()
shim.unlink()
occ.write_text('existing command')
assert 'Existing occ' in admin('setup',[]) and occ.read_text()=='existing command'
assert not app.exists()
occ.unlink()
if os.getenv('CASE') == 'private-check':
    # Reserve the same empty, private profile before installing the launcher.
    env['CLAUDE_CONFIG_DIR']=str(CONFIG.parent)
    original={'language':'English'}
    sp.run([*unprivileged(USER),'/bin/sh','-ec',
            """umask 077
mkdir -p "$CLAUDE_CONFIG_DIR"
echo 1 > "$CLAUDE_CONFIG_DIR/.openccmodels-profile"
printf '%s' "$1" > "$CLAUDE_CONFIG_DIR/settings.json"
""",'profile',json.dumps(original)],env=env,check=True)
    prior=json.loads(sp.run([*unprivileged(USER),str(binary),'auth','status','--json'],
                            cwd=LAB/'project',env=env,stdin=sp.DEVNULL,
                            capture_output=True,timeout=12).stdout)
    assert prior.get('loggedIn') is False and prior.get('configDirectory')==str(CONFIG.parent)
assert 'Ready.' in admin('setup',skip)
assert shim.is_symlink() and occ.is_symlink() and original_hash()==digest
assert sp.run([*unprivileged(USER),str(occ),'ci'],env=env,capture_output=True,timeout=8).returncode!=0
assert sp.run([*unprivileged(USER),str(occ)],env=env,stdin=sp.DEVNULL,capture_output=True,timeout=8).returncode!=0
admin('occ',[(prompt,'Anthropic'),(prompt,'1'),('API key (hidden)','')])
if os.getenv('CASE') == 'private-check':
    # No auth login, tokens or inference. Only the original CLI's own status and help.
    def check_cli(args, extra=None):
        return sp.run([*unprivileged(USER),str(shim),*args],env=dict(env,**(extra or {})),
                      cwd=LAB/'project',stdin=sp.DEVNULL,capture_output=True,timeout=12)
    status=json.loads(check_cli(['auth','status','--json']).stdout)
    login=check_cli(['auth','login','--help'])
    config=json.loads(CONFIG.read_text())
    providers=sp.run([*unprivileged(USER),str(LAB/'openccmodels'),'providers'],env=env,
                     capture_output=True,timeout=12)
    save('private_setup',dict(
        independent=status.get('configDirectory')==prior['configDirectory'],
        retained_preference=config.get('language')=='English',
        signed_out=status.get('loggedIn') is False,
        official_login=login.returncode==0 and b'--claudeai' in login.stdout,
        subscription=config.get('forceLoginMethod')=='claudeai' and 'apiKeyHelper' not in config,
        pinned=config['env']['ANTHROPIC_BASE_URL']=='https://127.0.0.1:19003',
        only_ci=[p['code'] for p in json.loads(providers.stdout)]==['ci'],
        blocked_identity=check_cli(['--version'],{'ANTHROPIC_API_KEY':'fixture'}).returncode!=0,
        no_inference=not EVENTS and not nonstream))
    assert all(RESULT['private_setup'].values())
removed=admin('uninstall',[('Continue removal','yes')])
assert not shim.is_symlink() and not occ.is_symlink() and original_hash()==digest
assert snapshot_default()==untouched
restored=json.loads(CONFIG.read_text())
save('clean_removal',dict(ended='removed' in removed,files_gone=not app.exists(),
                          preserved=all(restored.get(k)==v for k,v in original.items()),
                          extras=sorted(set(restored)-set(original))))
if os.getenv('CASE') == 'private-check':
    assert RESULT['clean_removal']['ended'] and not app.exists() and restored==original
    raise SystemExit(0)
# Seed only this disposable secondary profile with its own synthetic login helper.
write_config(dict(BASE,apiKeyHelper=synthetic_identity()))
assert 'Ready.' in admin('setup',[('omit unsigned reasoning','y' if consent else ''),(prompt,'')])
assert 'CheaperInference connected' in admin('occ',[(prompt,'1'),('API key (hidden)',AUTH[1])])
if not pair:
    assert 'Command Code connected' in admin('occ',[(prompt,'command code'),('API key (hidden)',AUTH[2])])
else:
    assert 'CheaperInference connected' in admin('occ',[(prompt,'CheaperInference'),('API key (hidden)',AUTH[1])])
save('occ_menu',dict(number=True,name=True,hidden=True,collision_preserved=True,removed=True))
(app/'sample.txt').write_text('fixture content')
(app/'sample.txt').chmod(0o644)
before=json.loads(CONFIG.read_text())
assert 'Ready.' in admin('setup',skip)
assert snapshot_default()==untouched
save('profile_setup',dict(default_unchanged=True,independent=CONFIG.exists(),implicit='CLAUDE_CONFIG_DIR' not in env))
save('setup',dict(idempotent=before==json.loads(CONFIG.read_text()),rows=len(before['modelPicker']['options']),
                   status=bool(before.get('statusLine')),service=json.loads((app/'install.json').read_text())['service']))
if os.environ.get('CASE') == 'retirement':
    # A single new external conversation, followed by consent and a real simulated user turn.
    initial_ids=transcripts()
    EVENTS.clear()
    pid,fd=shell()
    try:
        wait_ready(fd)
        enter(fd,'/model',1.5)
        os.write(fd,b'6')
        terminal.read(fd,1.4)
        enter(fd,'TURN_MARKER_0',3)
    finally:
        close_session(pid,fd)
    ids=transcripts()-initial_ids
    assert len(ids)==1
    ident=ids.pop()
    def original_file():
        return next((CONFIG.parent/'projects').glob('*/'+ident+'.jsonl'))
    original_bytes=original_file().read_bytes()
    assert any(e['prompt'] and e['port']==19001 for e in EVENTS)
    EVENTS.clear()
    cwd=os.getcwd()
    os.chdir('project')
    try:
        nonstream.clear()
        pid,fd=terminal.start(*unprivileged(USER),'/usr/bin/env','-i',*[k+'='+v for k,v in env.items()],
                              str(LAB/'openccmodels'),'uninstall')
        try:
            screen=terminal.read(fd,2)
            assert 'Continue removal' in screen
            screen=enter(fd,'yes',2)
            if 'Resume and type' not in screen:print('migration prompt absent',screen[-160:])
            assert 'Resume and type' in screen
            enter(fd,'yes',4)
            pre=len(EVENTS)+len(nonstream)
            enter(fd,'TURN_MARKER_1',3)
            reply=enter(fd,'/exit',4)

        finally:
            terminal.stop(pid,fd)
    finally:
        os.chdir(cwd)
    save('migration',dict(no_automatic_turn=pre==0,removed=not app.exists(),history_intact=original_file().read_bytes().startswith(original_bytes),
        native=any(e['prior'] and e['prompt'] and e['port']==19000 for e in EVENTS)))

    assert all(RESULT['migration'].values()) and snapshot_default()==untouched
    raise SystemExit(0)
for name,model in zip(['native','ci','cc'],MODELS[:2] if pair else MODELS):
    save(name,run_case(model=model))
EVENTS.clear()
nonstream.clear()
tracefile=LAB/'project/switches'
conf=json.loads(CONFIG.read_text())
obs=LAB/'trace.py'
obs.write_text("""import sys,json
d=json.load(sys.stdin)
with open('PATH','a') as f:
 print(json.dumps([d.get(k) for k in ('hook_event_name','source','from_model','to_model','requested_model')]),file=f)
""".replace('PATH',str(tracefile)))
obs.chmod(0o644)
for e in ['PreModelSwitch','PostModelSwitch','SessionStart']:
    conf['hooks'].setdefault(e,[]).append(dict(hooks=[dict(type='command',command='python3 '+str(obs))]))
write_config(conf)
def trace(name):
    lines=[json.loads(line) for line in tracefile.read_text().splitlines()] if tracefile.exists() else []
    tracefile.unlink(missing_ok=True)
    save('trace_'+name,lines)

pid,fd=shell()
try:
    wait_ready(fd)
    screen=enter(fd,'/providers',2)

    def press(key):
        os.write(fd,key)
        return terminal.read(fd,1.3)
    assert 'Manage' in screen and 'CheaperInference' in screen
    actions=press(b'\r')
    assert all(label in actions for label in ('Refresh','Disable','Update','Disconnect')), 'missing provider menu'
    feedback=press(b'\r')
    refreshed='catalogrefreshed' in feedback.lower().replace(' ','')
    save('menu',dict(refresh=refreshed,connected='Connected' in screen))
    assert refreshed
    if pair and not unsigned:
        def picker_ids():
            return [item['model'] for item in json.loads(CONFIG.read_text())['modelPicker']['options']]
        available=picker_ids()
        enter(fd,'/providers disable ci',1.5)
        disabled=not picker_ids()
        enter(fd,'/providers enable ci',1.5)
        enabled=picker_ids()==available
        enter(fd,'/providers',1.5)
        press(b'\x1b[B')
        press(b'\r')
        guidance=press(b'\r').lower().replace(' ','')
        save('provider_actions',dict(disabled=disabled,enabled=enabled,guidance='hiddenprompt' in guidance and 'choosecommandcode' in guidance and 'runocc' in guidance))
    toggle=enter(fd,'/status-line off',1.5)

    active=not json.loads(CONFIG.read_text()).get('statusLine')
    enter(fd,'/status-line on',1.5)
    menu=enter(fd,'/model',1.5).lower().replace(' ','')

    if pair and not unsigned:
        save('catalog',dict(ids=available,visible=all('cheaperinference·'+m in menu for m in ['shared','lab-coder','lab-reasoner']),filtered='incompatible' not in menu))
    save('ui',dict(providers='CheaperInference' in screen,off=active,on=bool(json.loads(CONFIG.read_text()).get('statusLine')),
                   picker='cheaperinference' in menu and 'sonnet' in menu and (('commandcode·shared' in menu) != pair),dispatches=len(EVENTS)+len(nonstream)))
    os.write(fd,b'\x1b')
    terminal.read(fd,.6)
    turns=[]
    choices = ['', '6', '7', '8', 'native'] if pair else ['', '6', '7', 'native']
    if unsigned:
        choices = ['', '6', 'native']
    for number,pick in enumerate(choices):
        if pair and pick in ('6','7','8'):
            expected_ci = {'6':'shared', '7':'lab-coder', '8':'lab-reasoner'}[pick]
        if pick=='native':
            menu=enter(fd,'/model',1.5)
            clean_menu=menu.lower().replace(" ","")
            match=re.search(r'(\d)\.sonnet',clean_menu)
            assert match
            os.write(fd,match[1].encode())
            reply=terminal.read(fd,2)
        elif pick:
            view=enter(fd,'/model',1.5)

            os.write(fd,pick.encode())
            reply=terminal.read(fd,1.8)
        if pick and ('switchmodel?' in reply.lower().replace(' ','') or 'entertoconfirm' in reply.lower().replace(' ','')):
            os.write(fd,b'\r')
            terminal.read(fd,1)
        EVENTS.clear()
        response=enter(fd,'TURN_MARKER_'+str(number),4)
        if unsigned and number == 2 and not consent:
            text=(response+press(b'\x0c')).replace(' ','').lower()
            save('retry_notice',dict(visible='retrying' in text,local_403='403openccmodelsblockedthisrequest' in text))
            save('unsigned_return',dict(
                earlier_turns=all(t['completed'] for t in turns),
                actionable='unsigned' in text and 'nothingwassent' in text,
                blocked=any(r.get('UnsignedReasoning') for r in json.loads((app/'state.json').read_text())['Sessions'].values()),
                no_502='502openccmodels' not in text,
                no_dispatch=not return_hits))
            assert all(RESULT['unsigned_return'].values())
            if RESULT['retry_notice']['visible']:
                assert RESULT['retry_notice']['local_403']
            raise SystemExit(0)
        if consent and number == 2:
            save('unsigned_return',dict(
                earlier_turns=all(t['completed'] for t in turns),
                completed='MOCK_OK' in response,
                consent=json.loads((app/'state.json').read_text()).get('OmitUnsignedThinking',False),
                native_only=bool(return_hits) and all(t['slot']==0 for t in return_hits),
                prior=any(t['stream'] and t['prior'] for t in return_hits),
                clean=all(t['clean'] for t in return_hits),
                history_preserved=any(b'Synthetic fixture' in file.read_bytes() for file in (CONFIG.parent/'projects').glob('*/*.jsonl')),
                no_retry='retrying' not in response.lower()))
            assert all(RESULT['unsigned_return'].values())
            raise SystemExit(0)
        if pair and not unsigned and number in (0,1,4):
            # The terminal updates only changed cells. Force a full redraw for the status line.
            compact=(response+press(b'\x0c')).replace(' ','')
            save('tokens', RESULT.get('tokens',True) and '10tokensin/30tokensout' in compact)
            save('speed_bar', RESULT.get('speed_bar',True) and bool(re.search(r'█▒░{8}~[0-9.]+TPS',compact)) and '%ctx' not in compact)
        print('turn',number,'completed', 'MOCK_OK' in response)
        turns.append(dict(completed='MOCK_OK' in response,markers=[e['port'] for e in EVENTS if number in e['markers']],ports=[e['port'] for e in EVENTS],prompt=[e['port'] for e in EVENTS if e['prompt']],
              prior=any(e['prior'] for e in EVENTS),auth=all(e['correct'] and e['model_ok'] for e in EVENTS)))
    save('switch',turns)
    trace('conversation')
    print('native picker events',RESULT['trace_conversation'][-2:])
    if pair:
        EVENTS.clear()
        nonstream.clear()
        def forget_prompt():
            enter(fd,'/providers',1.5)
            press(b'\r')
            for _ in range(3):
                press(b'\x1b[B')
            prompt=press(b'\r')
            assert 'Forget' in prompt
        forget_prompt()
        press(b'\r')
        kept=picker_ids()==available
        forget_prompt()
        press(b'\x1b[B')
        press(b'\r')
        save('disconnect',dict(cancelled=kept,removed=not picker_ids(),local=not EVENTS and not nonstream))
        assert all(RESULT['disconnect'].values())
    else:
        write_config(before)
finally:
    close_session(pid,fd)

if pair:
    assert RESULT['tokens'] and RESULT['speed_bar']
    assert RESULT['setup']['rows'] == 3
    assert RESULT['catalog']['ids'] == ['occ/ci/shared','occ/ci/lab-coder','occ/ci/lab-reasoner']
    assert RESULT['catalog']['visible'] and RESULT['catalog']['filtered']
    assert all(RESULT['provider_actions'].values())
    assert all(RESULT['ui'][k] for k in ('providers','picker','off','on'))
    assert RESULT['ui']['dispatches'] == 0
    assert all(t['completed'] and t['auth'] and t['prior'] and set(t['markers']) == {dest}
               for t,dest in zip(turns, [19000,19001,19001,19001,19000], strict=True))
    assert snapshot_default() == untouched
    save('pair_passed',True)
    raise SystemExit(0)

def secure(which='client'):
    ctx=ssl.create_default_context(cafile=str(app/'service.crt'))
    ctx.load_cert_chain(app/(which+'.crt'),app/(which+'.key'))
    return http.client.HTTPSConnection('127.0.0.1',19003,context=ctx,timeout=10)
def snapshot():
    with closing(secure('control')) as c:
        c.request('POST','/control',json.dumps({'Op':'status'}))
        return json.load(c.getresponse())
def connect(port=19003,cert=True):
    if port==19003:return secure()
    return http.client.HTTPSConnection('127.0.0.1',port,context=tls_client(cert),timeout=10)
with closing(secure()) as c:
    c.request('POST','/control',json.dumps({'Op':'status'}))
    res=c.getresponse()
    save('control_denied',res.status>=400 and b'Sessions' not in res.read())
# The load generator has no Claude Code process or SessionStart hook.
for model in MODELS:
    with closing(secure('control')) as c:
        c.request('POST','/control',json.dumps(dict(Op='start',Source='startup',
            Session='bench-'+model.replace('/','-'),Model=model)))
        assert c.getresponse().status==200
pid=snapshot()['PID']
idle=stats(pid)
time.sleep(2)
save('idle',dict(rss_mib=idle[0],cpu_ms=round((stats(pid)[1]-idle[1])*1000)))
save('direct',load(19004,4,None))
save('gateway',load(19003,4,pid))
with closing(secure()) as c:
    MODE='paced'
    status,first,end=post(c,MODELS[1])
    save('stream',dict(status=status,first_ms=round(first,2),end_ms=round(end,2)))
    MODE='redirect'
    EVENTS.clear()
    save('redirect',dict(status=post(c,MODELS[2])[0],ports=[e['port'] for e in EVENTS]))
    MODE='cancel'
    c.request('POST','/v1/messages',json.dumps({'model':MODELS[1],'stream':True}),{'x-claude-code-session-id':'bench-occ-ci-shared'})
    response=c.getresponse()
    response.read(1)
    response.close()
save('cancel',closed.wait(3))
MODE='ok'
EVENTS.clear()
with cf.ThreadPoolExecutor(4) as pool:
    results=list(pool.map(lambda m:invoke(['-p','sample','--model',m]),MODELS+[MODELS[1]]))
save('parallel',dict(ok=all(r['ok'] for r in results),ports=sorted(e['port'] for e in EVENTS),
    auth=all(e['correct'] and e['model_ok'] for e in EVENTS)))
CHECK.write_text(PROBE)
CHECK.chmod(0o644)
save('tool',run_case('bash',MODELS[1]))
if REPORT.exists():
    probe=json.loads(REPORT.read_text())
    save('profile_path_inherited',probe.pop('profile_env'))
    save('isolation',probe)
save('read',run_case('private',MODELS[1]))
save('ordinary_read',run_case('read',MODELS[1]))
save('secret_scan',not any(marker.encode() in p.read_bytes() for marker in AUTH[1:] for p in (LAB/'home').rglob('*') if p.is_file() and not p.is_symlink()))

# Repeat the precedence negative control after setup without modifying user settings.
override=LAB/'project/.claude/settings.local.json'
override.parent.mkdir(exist_ok=True)
assert not override.exists()
override.write_text(json.dumps({'env':{'ANTHROPIC_BASE_URL':'https://127.0.0.1:19005'}}))
os.chown(override,USER,USER)
alternate=Server(('127.0.0.1',19005),Mock)
alternate.slot=0
sslctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
sslctx.load_cert_chain(app/'service.crt',app/'service.key')
alternate.socket=sslctx.wrap_socket(alternate.socket,server_side=True)
threading.Thread(target=alternate.serve_forever,daemon=True).start()
try:
    conflict=run_case(model=MODELS[1])
    save('project_override',dict(ports=conflict['ports'],raw_id=conflict['raw_ci'],
        routing_protected=19005 not in conflict['ports']))
finally:
    override.unlink()
    alternate.shutdown()

os.kill(pid,signal.SIGTERM)
time.sleep(.4)
start_at=clock()
EVENTS.clear()
new=sp.run([*unprivileged(USER),str(LAB/'openccmodels'),'start'],env=env,input=b'{"hook_event_name":"SessionStart","source":"resume"}',capture_output=True,timeout=10)
assert new.returncode==0
save('start_ms',round((clock()-start_at)*1000,1))
save('restart',dict(new_pid=snapshot()['PID']!=pid,available=snapshot()['Available']))
with closing(secure()) as c:
    save('after_restart',dict(status=post(c,MODELS[1])[0],dispatches=len(EVENTS)))
admin('uninstall',[('Continue removal','pending')])
save('pending',dict(frozen=snapshot()['Frozen'],configuration=json.loads(CONFIG.read_text())['env']['ANTHROPIC_BASE_URL'].endswith(':19003')))

r=RESULT
checks={
 'setup':r['setup']['idempotent'] and r['setup']['rows']==2 and r['setup']['status'],
 'removal':all(r['clean_removal'][k] for k in ('ended','files_gone','preserved')) and not r['clean_removal']['extras'],
 'ui':all(r['ui'][k] for k in ('providers','picker','off','on')) and not r['ui']['dispatches'],
 'routes':all(r[k]['ok'] and r[k]['auth'] and r[k]['ports']==[19000+i] for i,k in enumerate(['native','ci','cc'])),
 'conversation':all(t['completed'] and t['prior'] and t['auth'] and set(t['markers'])=={dest}
          for t,dest in zip(r['switch'],[19000,19001,19002,19000],strict=True)),
 'tools':r['tool']['command_completed'] and r['tool']['tool_result'] and not any(r['isolation'].values())
      and r['read']['tool_result'] and not r['read']['read_marker'] and r['ordinary_read']['read_marker'],
 'default_profile':snapshot_default()==untouched,
 'credentials':r['secret_scan'] and r['control_denied'],
 'stream':r['stream']['status']==200 and r['stream']['end_ms']-r['stream']['first_ms']>30 and r['cancel'],
 'parallel':r['parallel']['ok'] and r['parallel']['auth'] and r['parallel']['ports']==[19000,19001,19001,19002],
 'no_redirect':r['redirect']==dict(status=502,ports=[19002]),
 'restart':r['restart']==dict(new_pid=True,available=[True,False,False]) and r['after_restart']==dict(status=403,dispatches=0),
 'pending':all(r['pending'].values()),
}
save('checks',checks)
save('routing_gate',r['project_override']['routing_protected'] and r['project_override']['ports']==[19001])
assert RESULT['routing_gate']
assert all(checks.values()),[k for k in checks if not checks[k]]
