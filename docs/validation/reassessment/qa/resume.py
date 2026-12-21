def synthetic_identity():
    helper=LAB/'fixture-id'
    helper.write_text('#!/bin/sh\\nprintf %s mock-native\\n'.replace('\\n','\n'))
    helper.chmod(0o755)
    return str(helper)

# The session store remains exclusively under Claude Code's control.
def shell(args=()):
    env=client_env(19003)
    for k in MANAGED:
        del env[k]
    env.pop('ANTHROPIC_API_KEY')
    before=os.getcwd()
    os.chdir('project')
    try:
        return terminal.start(*unprivileged(USER),'/usr/bin/env','-i',
                              *[k+'='+v for k,v in env.items()], str(LAB/'claude'),*args)
    finally:
        os.chdir(before)

def enter(fd,text,delay=1):
    os.write(fd,text.encode())
    terminal.read(fd,0.35)
    os.write(fd,b'\r')
    return terminal.read(fd,delay)

def close_session(pid,fd):
    # Graceful exit, with a bounded lab cleanup if the TUI is still prompting.
    try:
        enter(fd,'/exit',1)
        for i in range(10):
            if os.waitpid(pid,os.WNOHANG)[0]:
                os.close(fd)
                return True
            time.sleep(.1)
    except OSError:
        pass
    terminal.stop(pid,fd)
    return False

def wait_ready(fd):
    initial=terminal.read(fd,3)
    if 'trustthisfolder' in initial.lower().replace(' ',''):
        os.write(fd,b'\x1b[B')
        terminal.read(fd,.3)
        os.write(fd,b'\r')
        terminal.read(fd,3)

def transcripts():
    return {f.stem for f in (CONFIG.parent/'projects').glob('*/*.jsonl') if len(f.stem)==36}

def dialog(label, prompt, args=(), pick=None):
    before=transcripts()
    EVENTS.clear()
    pid,fd=shell(args)
    info={}
    try:
        wait_ready(fd)
        terminal.read(fd,1.5)
        if pick:
            menu=enter(fd,'/model',1.5).lower().replace(' ','')
            info['rows']=all(k in menu for k in ['cheaperinferencelab','commandcodelab'])
            if info['rows']:
                os.write(fd,pick.encode())
                terminal.read(fd,1)
        screen=enter(fd,prompt,5)
        info['screen_reply']='mock_ok' in screen.lower().replace(' ','')
    finally:
        info['clean_exit']=close_session(pid,fd)
    ids=transcripts()-before
    info['new_sessions']=len(ids)
    info['messages']=[{k:e[k] for k in ('port','route','alpha','bravo','reply','follow','correct')} for e in EVENTS]
    info['setting']= {MODELS[0]:'Claude',MODELS[1]:'CI',MODELS[2]:'CC'}.get(json.loads(CONFIG.read_text()).get('model'),'default/other')
    save(label,info)
    return next(iter(ids)) if len(ids)==1 else None

gateway=start()
try:
    direct=dict(MANAGED,ANTHROPIC_BASE_URL='https://127.0.0.1:19004',
        CLAUDE_CODE_CLIENT_CERT=str(LAB/'direct.crt'),CLAUDE_CODE_CLIENT_KEY=str(LAB/'identity/direct.key'))
    original=dict(theme='dark',model=MODELS[0],env=direct,apiKeyHelper=synthetic_identity())
    write_config(original)
    dialog('native_before','NATIVE_BEFORE')
    assert enroll()
    write_config(dict(original,env=MANAGED,modelPicker={'options':ROWS}))
    a=dialog('first','ALPHA_NOTE',pick='6')
    b=dialog('second','BRAVO_NOTE',pick='7')
    assert json.loads(CONFIG.read_text()).get('model') in MODELS[1:]
    # Replace only the policy created by this disposable test.
    assert json.loads(POLICY.read_text())==policy()
    guard=POLICY.with_suffix('.next')
    guard.write_text(json.dumps({'allowedProviders':[]}))
    guard.chmod(0o644)
    guard.replace(POLICY)
    halt(gateway)
    (LAB/'identity/client.key').unlink()
    write_config(original)
    assert json.loads(CONFIG.read_text())==original
    POLICY.unlink()
    save('cleanup',{'original_restored':True,'gateway_stopped':gateway.poll() is not None,
                    'gateway_key_removed':not (LAB/'identity/client.key').exists(),
                    'policy_removed':not POLICY.exists()})
    dialog('continue','RESUME_NOTE',args=['--continue'])
    if a:
        dialog('resume_first','RESUME_NOTE',args=['--resume',a])
    if b:
        dialog('resume_second','RESUME_NOTE',args=['--resume',b])
    dialog('native_after','NATIVE_AFTER')
finally:
    if gateway.poll() is None:
        halt(gateway)
