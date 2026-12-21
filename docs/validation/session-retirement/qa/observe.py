"""Record only the model and event for these fixed synthetic fixtures."""
import json, sys
from pathlib import Path
row=json.load(sys.stdin)
def classify(x):
    if x in ('occ/ci/shared','occ/cc/shared','shared'):
        return x
    if str(x).startswith('claude-') or x=='sonnet':
        return 'Claude'
    return 'unknown' if x else None
with (Path.home()/'events').open('a') as f:
    record=dict(event=row.get('hook_event_name'),source=row.get('source'),
                model=classify(row.get('model') or row.get('to_model')))
    record['id']=row.get('session_id')
    print(json.dumps(record),file=f)
