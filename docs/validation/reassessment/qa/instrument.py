"""Only boolean observations from the synthetic Messages receiver are exported."""
from pathlib import Path
import sys
p=Path(sys.argv[1])
code=p.read_text()
def replace(old,new):
    global code
    assert code.count(old)==1,old
    code=code.replace(old,new)

replace('context.load_verify_locations("client.crt")',
        'context.load_verify_locations("direct.crt" if server.server_port == 19004 else "client.crt")')
replace('EVENTS.append(dict(slot=slot,', '''history=str(body.get("messages",[]))
        EVENTS.append(dict(
            alpha="ALPHA_NOTE" in history, bravo="BRAVO_NOTE" in history,
            follow="RESUME_NOTE" in history, reply="MOCK_OK" in history,
            route=("CI" if model==MODELS[1] else "CC" if model==MODELS[2] else
                   "translated" if model=="shared" else "Claude" if str(model).startswith("claude-") else "other"),
            marker="MCP_MARK" in last, inner="INNER_NET" in last, outer="OUTER_NET" in last,
            task="CHILD_NOTE" in last, agent_listed=any(t.get("name")=="Agent" for t in body.get("tools",[])),
            mcp_listed=any(t.get("name")=="mcp__review__mark" for t in body.get("tools",[])),
            slot=slot,''')
if sys.argv[2]=='permissions':
    first=code.index('        tool = MODE in')
    last=code.index('            send("content_block_start"',first)
    code=code[:first]+'''        call=choose_call(body,last,result)
        tool=call is not None
        if tool:
            name,args=call
'''+code[last:]
p.write_text(code)
