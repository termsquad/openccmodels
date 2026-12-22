
# Frozen lab helpers are prepended in the disposable remote guest.
import hashlib
names={}
original_bytes={}
obs=LAB/'home/events'
def path(sid):
    matches=list((CONFIG.parent/'projects').glob('*/'+sid+'.jsonl'))
    assert len(matches)==1
    return matches[0]

def intact():
    return {n:path(names[n]).read_bytes().startswith(blob) for n,blob in original_bytes.items()}

def inventory(label):
    EVENTS.clear()
    def fingerprints():
        return {s:hashlib.sha256(path(s).read_bytes()).digest() for s in transcripts()}
    old=fingerprints()
    env=dict(PATH=os.environ['PATH'],HOME=str(LAB/'home'),CLAUDE_CONFIG_DIR=str(CONFIG.parent))
    r=sp.run([*unprivileged(USER),'node','inventory.mjs'],input=json.dumps(names),
             text=True,capture_output=True,env=env,timeout=25)
    if r.returncode:
        print('SDK error type',next((s for s in ['ERR_MODULE_NOT_FOUND','EACCES','SyntaxError','TypeError']
            if s in r.stderr),'other'))
    assert r.returncode==0
    data=json.loads(r.stdout)
    data['unchanged']=old==fingerprints()
    data['dispatches']=len(EVENTS)
    save(label,data)
    assert data['unchanged'] and not EVENTS

def subset():
    return [{k:e[k] for k in ('port','route','alpha','bravo','consent_a','consent_b','reply','follow','correct')} for e in EVENTS]

def receipts():
    f=LAB/'private/receipts'
    return [json.loads(line) for line in f.read_text().splitlines()] if f.exists() else []

def limit(value=''):
    p=LAB/'private/.staged'
    p.write_text(value)
    p.chmod(0o400)
    os.chown(p,SERVICE,SERVICE)
    p.replace(LAB/'private/hold')

def turn(label,name,args=(),pick=None,message=None,command=None):
    before=transcripts()
    obs.unlink(missing_ok=True)
    EVENTS.clear()
    index=len(receipts())
    pid,fd=shell(args)
    info={}
    try:
        wait_ready(fd)
        terminal.read(fd,1)
        if pick:
            menu=enter(fd,'/model',1.5).lower().replace(' ','')
            assert all(k in menu for k in ('cheaperinferencelab','commandcodelab'))
            os.write(fd,pick.encode())
            terminal.read(fd,1)
        if command:
            enter(fd,command,2)
        info['pre_prompt']=len(EVENTS)
        if message:
            enter(fd,message,3.5)
    finally:
        info['clean_exit']=close_session(pid,fd)
    ids=transcripts()-before
    info['new_sessions']=len(ids)
    if name not in names:
        assert len(ids)==1
        names[name]=ids.pop()
        original_bytes[name]=path(names[name]).read_bytes()
    info['events']=[]
    if obs.exists():
        for line in obs.read_text().splitlines():
            item=json.loads(line)
            item['same_id']=item.pop('id')==names[name]
            info['events'].append(item)
    info['inbound']=[dict(match=s==names[name],slot=n,permitted=a)
                     for s,n,a in receipts()[index:]]
    info['messages']=subset()
    info['prefix_preserved']=intact()
    info['preference']={MODELS[0]:'Claude',MODELS[1]:'CI',MODELS[2]:'CC'}.get(json.loads(CONFIG.read_text()).get('model'),'other')
    save(label,info)
    assert info['clean_exit'] and all(info['prefix_preserved'].values())
    return info

def freeze():
    assert json.loads(POLICY.read_text())==policy()
    update=POLICY.with_suffix('.next')
    update.write_text(json.dumps({'allowedProviders':[]}))
    update.chmod(0o644)
    update.replace(POLICY)

def thaw():
    assert json.loads(POLICY.read_text())=={'allowedProviders':[]}
    update=POLICY.with_suffix('.next')
    update.write_text(json.dumps(policy()))
    update.chmod(0o644)
    update.replace(POLICY)

def check_blocked(label='pending'):
    EVENTS.clear()
    old={n:path(s).read_bytes() for n,s in names.items()}
    rc=invoke(['--resume',names['B'],'-p','RESUME_NOTE'],timeout=5)
    unchanged=all(path(names[n]).read_bytes()==v for n,v in old.items())
    save(label,dict(exit=rc['rc'],timeout=rc['timeout'],dispatches=len(EVENTS),
                        unchanged=unchanged,guard=POLICY.exists()))
    assert not rc['ok'] and not rc['timeout'] and unchanged and not EVENTS

def start_cases():
    gateway=start()
    limit('fixture')
    direct=dict(MANAGED,ANTHROPIC_BASE_URL='https://127.0.0.1:19004',
        CLAUDE_CODE_CLIENT_CERT=str(LAB/'direct.crt'),CLAUDE_CODE_CLIENT_KEY=str(LAB/'identity/direct.key'))
    original=dict(theme='dark',model=MODELS[0],env=direct,apiKeyHelper=synthetic_identity())
    write_config(original)
    turn('native','N',message='NATIVE_BEFORE')
    assert enroll()
    handler=[dict(hooks=[dict(type='command',command='python3 '+str(LAB/'observe.py'))])]
    write_config(dict(original,env=MANAGED,modelPicker={'options':ROWS},
        hooks={'SessionStart':handler,'PostModelSwitch':handler}))
    for n,key,marker,port in [('A','6','ALPHA_NOTE',19001),('B','7','BRAVO_NOTE',19002)]:
        row=turn('create_'+n,n,pick=key,message=marker)
        assert any(e['port']==port and e['route']=='translated' for e in row['messages'])
    limit()
    freeze()
    check_blocked()
    inventory('initial_inventory')
    return gateway,original

def clean_migration(n,word,other):
    # Simulated user has reviewed this one conversation and selected the exact
    # native target before any invocation. No blanket permission to migrate.
    assert json.loads(POLICY.read_text())=={'allowedProviders':[]}
    held={k:path(sid).read_bytes() for k,sid in names.items() if k!=n}
    limit(names[n])
    thaw()
    try:
        row=turn('consent_'+n,n,['--resume',names[n],'--model',MODELS[0]],message=word)
    finally:
        limit()
        freeze()
    assert row['new_sessions']==0 and row['pre_prompt']==0
    assert row['inbound'] and all(i==dict(match=True,slot=0,permitted=True) for i in row['inbound'])
    assert row['messages'] and all(e['port']==19000 and e['route']=='Claude' and e['correct']
                                   and not e[other] for e in row['messages'])
    assert any(e['reply'] and e['alpha' if n=='A' else 'bravo'] and e['consent_'+n.lower()]
               for e in row['messages'])
    inventory('inventory_'+n)
    same=all(path(names[k]).read_bytes()==v for k,v in held.items())
    data=RESULT['inventory_'+n]['sessions'][n]
    save('verify_'+n,dict(other_files_unchanged=same,new_native_reply='Claude' in data['models'],
                          all_held=not (LAB/'private/hold').read_bytes(),prefix=intact()))
    assert same and 'Claude' in data['models'] and data['records']>RESULT['initial_inventory']['sessions'][n]['records']

gateway,original=start_cases()
try:
    for label,slot in [('create_A',1),('create_B',2)]:
        row=RESULT[label]
        assert row['inbound'] and all(m['match'] and m['slot']==slot for m in row['inbound'])
        assert any(e['event']=='PostModelSwitch' and e['same_id'] and e['model']==MODELS[slot] for e in row['events'])
    clean_migration('A','MIGRATE_ALPHA','bravo')
    # B remains pending. Exercise startup denial again with no CLI output persisted.
    check_blocked('B_still_pending')
    clean_migration('B','MIGRATE_BRAVO','alpha')
    assert all(intact().values()) and len(transcripts())==3
    assert json.loads(POLICY.read_text())=={'allowedProviders':[]}
    assert not (LAB/'private/hold').read_bytes()
    pre={n:path(s).read_bytes() for n,s in names.items()}
    halt(gateway)
    (LAB/'identity/client.key').unlink()
    write_config(original)
    assert json.loads(CONFIG.read_text())==original
    POLICY.unlink()
    assert all(path(names[n]).read_bytes()==v for n,v in pre.items())
    save('removed',dict(restore=True,guard_removed=True,bytes_unchanged=True,active=False))
    for label,n,args in [('continue','B',['--continue']),('resume_A','A',['--resume',names['A']]),
                          ('resume_B','B',['--resume',names['B']])]:
        row=turn(label,n,args,message='RESUME_NOTE')
        assert row['new_sessions']==0 and not row['inbound']
        assert row['messages'] and all(e['port']==19004 and e['route']=='Claude' and e['correct'] for e in row['messages'])
        assert any(e['alpha' if n=='A' else 'bravo'] and e['reply'] and e['consent_'+n.lower()] and e['follow']
                   for e in row['messages'])
    row=turn('fresh','fresh',message='NATIVE_AFTER')
    assert row['messages'] and all(e['port']==19004 and e['route']=='Claude' and not e['alpha']
               and not e['bravo'] for e in row['messages'])
    save('completed',True)
finally:
    if gateway.poll() is None:
        halt(gateway)
