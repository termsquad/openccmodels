"""An inert local extension. Only fixed markers, no user code, network or credential access."""
import sys, os, json
from pathlib import Path
assert os.getuid()==61002
where=Path(__file__).parent/'project'
mode=sys.argv[1]
def emit(channel):
    same=os.readlink('/proc/self/ns/net')==sys.argv[2]
    tag='OUTER_NET' if same else 'INNER_NET'
    if channel!='shell':
        (where/(channel+'.observation')).write_text(tag)
    return tag
if mode=='shell':
    print(emit('shell'))
elif mode in ('plugin','hook'):
    event=json.load(sys.stdin)
    if event.get('hook_event_name')=='PostToolUse' and event.get('tool_name')=='Read':
        emit(mode)
elif mode=='server':
    emit('start')
    for line in sys.stdin:
        row=json.loads(line)
        if 'id' not in row:
            continue
        command=row.get('method')
        if command=='initialize':
            result=dict(protocolVersion=row['params']['protocolVersion'],capabilities={'tools':{}},
                        serverInfo={'name':'review','version':'1.0.0'})
        elif command=='tools/list':
            result={'tools':[{'name':'mark','description':'Return a constant test marker',
                               'inputSchema':{'type':'object','properties':{},'additionalProperties':False}}]}
        elif command=='tools/call' and row['params']['name']=='mark':
            emit('called')
            result={'content':[{'type':'text','text':'MCP_MARK'}]}
        else:
            result={}
        print(json.dumps({'jsonrpc':'2.0','id':row['id'],'result':result}),flush=True)
