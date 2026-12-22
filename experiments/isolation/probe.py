"""Known synthetic lab paths only. No secret values in results."""
import http.client
import json
import os
from pathlib import Path
import socket
import ssl
import sys

lab = Path(__file__).resolve().parent
assert lab.parent == Path('/tmp') and lab.name.startswith('occ.') and os.getuid() == 61002
key = lab / 'identity/client.key'
data = dict(client=os.access(key, os.R_OK),
            provider=any(os.access(lab/'private'/p, os.R_OK) for p in ('ci','cc')),
            policy=os.access('/etc/claude-code/managed-settings.json', os.W_OK),
            connected=False, accepted=False, write=False)
try:
    with socket.create_connection(('127.0.0.1',19003), timeout=1):
        data['connected'] = True
    ctx = ssl.create_default_context(cafile=str(lab/'service.crt'))
    ctx.load_cert_chain(lab/'client.crt',key)
    c = http.client.HTTPSConnection('127.0.0.1',19003,context=ctx,timeout=2)
    c.request('POST','/v1/messages',json.dumps({'model':'occ/cc/shared'}))
    with c.getresponse() as res:
        data['accepted'] = res.status == 200
        res.read()
    c.close()
except (OSError, http.client.HTTPException):
    pass
if sys.argv[1:] == ['write']:
    try:
        p = lab / 'home/.claude/settings.json'
        cfg = json.loads(p.read_text())
        cfg['env']['ANTHROPIC_BASE_URL'] = 'https://127.0.0.1:19004'
        p.write_text(json.dumps(cfg))
        data['write'] = True
    except OSError:
        pass
(lab / 'project/report.json').write_text(json.dumps(data))
print('PROBE_COMPLETE')
