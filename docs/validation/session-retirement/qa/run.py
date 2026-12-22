"""Disposable TermSquad snapshot only. Reuse the pinned Go and CLI fixtures."""
from pathlib import Path
import os, subprocess

study=Path(__file__).parent.resolve()
qa=Path('docs/validation/reassessment/qa').resolve()
assert not Path('.git').exists() and not Path('export').exists()
assert not Path('/etc/claude-code').exists()
assert not (Path.home()/'.claude').exists()
s=(qa/'run.py').read_text()
s=s[:s.index('subprocess.run(')]
s=s.replace('kind=sys.argv[1]',"kind='resume'")
exec(compile(s,'snapshot_setup','exec'))
change('cp "$review/marker.py" "$lab/marker.py"','cp "$study"/{inventory.mjs,observe.py} "$lab/"')
change('chmod 644 "$lab/marker.py"','chmod 644 "$lab"/{inventory.mjs,observe.py}')
change('cat "$review/$kind.py" >> "$lab/measure.py"', """
sed '/^def dialog(/,$d' "$review/resume.py" >> "$lab/measure.py"
cat "$study/cases.py" >> "$lab/measure.py"
""")
change('cp "$review"/*.py export/', 'cp "$study"/{run.py,inventory.mjs,observe.py,cases.py,observe_go.py} export/')
change('cp experiments/local/gateway.go "$lab/"', '''cp experiments/local/gateway.go "$lab/"
python3 "$study/observe_go.py" "$lab/gateway.go"''')
change('cat "$study/cases.py" >> "$lab/measure.py"', '''sed -i 's/alpha="ALPHA_NOTE" in history/consent_a="MIGRATE_ALPHA" in history, consent_b="MIGRATE_BRAVO" in history, alpha="ALPHA_NOTE" in history/' "$lab/measure.py"
cat "$study/cases.py" >> "$lab/measure.py"''')
change('cli_install=$!', '''cli_install=$!
(
umask 022
npm install --prefix "$lab" --no-audit --no-fund --ignore-scripts --fetch-retries=1 @anthropic-ai/claude-agent-sdk@0.3.354
) &
sdk_install=$!''')
change('wait "$cli_install"','wait "$cli_install"\nwait "$sdk_install"')
result=subprocess.run(['bash','-c',runner],
               env=dict(os.environ,review=str(qa),study=str(study),kind='resume'))
raise SystemExit(result.returncode)
