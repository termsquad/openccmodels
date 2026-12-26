"""Exercise the actual npm artifact as a signed-out user in a network namespace."""
import json
import os
from pathlib import Path
import subprocess as sp
import terminal

home = Path.home()
app = home / '.local/share/openccmodels'
profile = home / '.local/share/openccmodels-claude'
launcher = home / '.local/bin/claude'
original = Path.cwd().parent / 'claude'
assert os.geteuid() and home.is_mount() and not any(home.iterdir())
assert len(Path('/proc/net/route').read_text().splitlines()) == 1
assert not (Path.cwd() / 'node_modules/.bin/claude').exists()
assert not any(Path(p, 'go').exists() for p in os.environ['PATH'].split(':'))
stock = home / '.claude/settings.json'
stock.parent.mkdir()
stock.write_text('{"language":"English"}')
before = stock.read_bytes()

def run(*argv, **extra):
    return sp.run(argv, capture_output=True, timeout=30, text=True, env={**os.environ, **extra})

def dialog(command, prompt, answer):
    pid, fd = terminal.start(*command)
    try:
        screen = ''
        for _ in range(150):
            screen += terminal.read(fd, .15)
            if prompt in screen:
                break
        assert prompt in screen, screen[-350:]
        os.write(fd, answer.encode()+b'\r')
        screen += terminal.read(fd, 6)
        return screen
    finally:
        terminal.stop(pid, fd)

def setup():
    screen = dialog(['npx','openccmodels','setup'], 'Provider number or name', '')
    assert 'Ready.' in screen and 'CheaperInference' in screen and 'Command Code' not in screen

manifest = json.loads(Path('node_modules/openccmodels/package.json').read_text())
assert manifest['private'] and not manifest.get('scripts')
assert manifest['os'] == ['linux'] and manifest['cpu'] == ['x64']
assert run('npx','openccmodels','--version').stdout.strip() == manifest['version']
assert 'setup' in run('npx','openccmodels','--help').stdout
assert run('npx','openccmodels','setup').returncode != 0
assert not app.exists() and not profile.exists()
setup()
settings = profile / 'settings.json'
snapshot = settings.read_bytes()
config = json.loads(snapshot)
assert config['sandbox']['failIfUnavailable'] and config['statusLine']
assert config['env']['ANTHROPIC_BASE_URL'] == 'https://127.0.0.1:19003'
assert launcher.is_symlink() and (home/'.local/bin/occ').is_symlink()
assert os.access(app/'dist/gateway',os.X_OK)
setup()
assert settings.read_bytes() == snapshot
assert run('claude','--version').stdout.startswith('2.1.354 ')
assert run('claude','--version',ANTHROPIC_API_KEY='fixture').returncode != 0
assert run('claude','--version',HOME='/tmp').returncode != 0
assert json.loads(run('claude','auth','status','--json').stdout)['loggedIn'] is False
assert 'CheaperInference' in dialog(['occ'],'Provider number or name','')
assert 'OpenCCModels removed.' in dialog(['npx','openccmodels','uninstall'],'Continue removal','yes')
assert not launcher.is_symlink() and not (home/'.local/bin/occ').is_symlink()
assert not app.exists() and original.exists() and stock.read_bytes() == before
assert json.loads(settings.read_text()) == {}
print('PASS: offline npx, identity refusal, setup twice, launcher, occ, uninstall and restoration')

# Run the unpublished archive by absolute path in a directory with no node_modules.
os.chdir(original.parent / 'standalone')
archive = next(original.parent.glob('openccmodels-*.tgz'))
npx = ['npx','--yes','--package='+str(archive),'openccmodels']
assert 'Ready.' in dialog([*npx,'setup'],'Provider number or name','')
assert run('claude','--version').stdout.startswith('2.1.354 ')
assert 'OpenCCModels removed.' in dialog([*npx,'uninstall'],'Continue removal','yes')
assert stock.read_bytes() == before and not app.exists() and not launcher.is_symlink()
print('PASS: standalone tarball through npx --package')
