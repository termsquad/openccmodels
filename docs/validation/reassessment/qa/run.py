"""Run only in a clean TermSquad snapshot, from the repository root."""
from pathlib import Path
import subprocess
import sys
import os

assert not Path('.git').exists() and not Path('export').exists()
assert not Path('/etc/claude-code').exists()
assert not (Path.home()/'.claude').exists()
here=Path(__file__).parent
kind=sys.argv[1]
assert kind in ('resume','permissions')
runner=Path('experiments/isolation/run.sh').read_text()
def change(old,new):
    global runner
    assert runner.count(old)==1,old
    runner=runner.replace(old,new)

change('cat experiments/isolation/suite.py >> "$lab/measure.py"', '''
sed '/^gateway=start()/,$d' experiments/isolation/suite.py >> "$lab/measure.py"
python3 "$review/instrument.py" "$lab/measure.py" "$kind"
cp "$review/marker.py" "$lab/marker.py"
chmod 644 "$lab/marker.py"
cat "$review/$kind.py" >> "$lab/measure.py"
''')
change('cp -r experiments/isolation export/source','cp "$review"/*.py export/')
change('for name in service client other;', 'for name in service client other direct;')
change('chown 61002:61002 client.key','chown 61002:61002 client.key direct.key')
change('mv client.key identity/client.key','mv client.key identity/client.key\nmv direct.key identity/direct.key')
change('curl -fsSL','curl --retry 2 -fsSL')
subprocess.run(['bash','-c',runner],check=True,
               env=dict(os.environ,review=str(here.resolve()),kind=kind))
