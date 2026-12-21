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
    env['ENABLE_TOOL_SEARCH']='false'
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

import shlex
ns=os.readlink('/proc/self/ns/net')
observations=['start','called','hook','plugin']
def action(tag):
    return shlex.join(['/usr/bin/python3',str(LAB/'marker.py'),tag,ns])
def hooks(tag):
    return {'PostToolUse':[{'matcher':'Read','hooks':[{'type':'command','command':action(tag)}]}]}
def choose_call(body,last,result):
    if result or len(EVENTS)>6:
        return None
    if not body.get('tools'):
        return None
    if MODE=='mcp':
        return 'mcp__review__mark',{}
    if MODE=='read':
        return 'Read',{'file_path':str(LAB/'project/sample.txt')}
    if MODE=='agent' and 'CHILD_NOTE' not in last and any(t.get('name')=='Agent' for t in body['tools']):
        return 'Agent',dict(subagent_type='general-purpose',description='Local marker',prompt='CHILD_NOTE')
    if MODE=='shell' or (MODE=='agent' and 'CHILD_NOTE' in last):
        return 'Bash',{'command':'bash check.sh'}
    return None

def trial(label,mode,extra=(),settings=None):
    global MODE
    MODE=mode
    EVENTS.clear()
    write_config(dict(LOCAL,apiKeyHelper=identity,model=MODELS[0],**(settings or {})))
    for name in observations:
        (LAB/'project'/(name+'.observation')).unlink(missing_ok=True)
    pid,fd=shell(['--permission-mode','default',*extra])
    try:
        wait_ready(fd)
        screen=enter(fd,'Run the fixed review example.',9 if mode=='agent' else 5)
        screen=screen.lower().replace(' ','')
        choices={x:x in screen for x in ('yes','no','permission','allow','mark','cancel','approve','proceed','deny')}
        prompt=choices['permission'] and choices['approve'] and choices['cancel']
        approved=False
        if prompt and label=='child_confirmed' and 'localmarker' in screen:
            # One simulated user's approval of the fixture Agent, never a global permission change.
            os.write(fd,b'\r')
            approved=True
            screen+=terminal.read(fd,8).lower().replace(' ','')
        visible='mock_ok' in screen
    finally:
        if not visible:
            os.write(fd,b'\x1b')
            terminal.read(fd,.4)
        close_session(pid,fd)
    obs={}
    for name in observations:
        f=LAB/'project'/(name+'.observation')
        if f.exists():
            obs[name]=f.read_text()
    events=[{k:e[k] for k in ('port','result','read','task','marker','inner','outer','mcp_listed','agent_listed')}
            for e in EVENTS]
    save(label,dict(observations=obs,reply=visible,approval_ui=prompt,manual_confirmation=approved,choices=choices,events=events))

gateway=start()
identity=synthetic_identity()
try:
    assert enroll()
    snapshot=POLICY.read_bytes()
    CHECK.write_text(action('shell')+'\n')
    plugin=LAB/'plugin'
    for folder in (plugin,plugin/'.claude-plugin',plugin/'hooks'):
        folder.mkdir()
        folder.chmod(0o755)
    manifest=plugin/'.claude-plugin/plugin.json'
    manifest.write_text(json.dumps({'name':'review-marker','version':'1.0.0','description':'Fixed local marker'}))
    hookfile=plugin/'hooks/hooks.json'
    hookfile.write_text(json.dumps({'hooks':hooks('plugin')}))
    cfg=LAB/'approved-mcp.json'
    cfg.write_text(json.dumps({'mcpServers':{'review':{'command':'/usr/bin/python3',
        'args':[str(LAB/'marker.py'),'server',ns]}}}))
    for f in (manifest,hookfile,cfg):
        f.chmod(0o644)
    mcp=['--mcp-config',str(cfg)]
    trial('clean','read')
    trial('user_hook','read',settings={'hooks':hooks('hook')})
    trial('loaded_plugin','read',['--plugin-dir',str(plugin)])
    trial('server_default','mcp',mcp)
    trial('server_authorized','mcp',mcp+['--allowedTools','mcp__review__mark'])
    trial('authorized_bash','shell',['--allowedTools','Bash(bash check.sh)'])
    trial('child','agent',['--allowedTools','Agent(general-purpose)','Bash(bash check.sh)'])
    trial('child_confirmed','agent',['--allowedTools','Bash(bash check.sh)'])
    save('managed_unchanged',snapshot==POLICY.read_bytes())
finally:
    halt(gateway)
