#!/bin/bash
# Private, disposable Linux guest only. No inputs or outputs through an agent job.
set -euo pipefail
umask 077
ulimit -c 0
if [[ $EUID == 0 || ! -t 0 || ! -t 1 || ! -t 2 || -e .git || -e /etc/claude-code ]]; then
  echo 'Blocked. A clean guest and independent private terminal are required.' >&2
  exit 2
fi
read -r -p 'Confirm this is a private, unrecorded guest terminal outside agent control [type private]: ' answer
[[ $answer == private ]] || exit 2
for dep in node npm python3 go bwrap socat openssl; do
  command -v "$dep" >/dev/null || { echo "Missing guest prerequisite $dep" >&2; exit 2; }
done
lab=$(mktemp -d /tmp/occ.XXXXXXXX)
trap 'rm -rf -- "$lab"' EXIT
mkdir -p "$lab/home/.local/bin" "$lab/admin" "$lab/project" "$lab/src"
cp -R cli gateway plugin package.json package-lock.json tsconfig.json qa "$lab/src/"
cd "$lab/src"
export HOME="$lab/home"
# Start with a clean environment before invoking any package manager or CLI.
exec_path="/usr/local/bin:/usr/bin:/bin:/usr/local/go/bin"
env -i HOME="$HOME" PATH="$exec_path" LANG=C.UTF-8 npm install --prefix "$lab/original" \
  --no-audit --no-fund @anthropic-ai/claude-code@2.1.354
original=$(readlink -f "$lab/original/node_modules/.bin/claude")
env -i HOME="$HOME" PATH="$exec_path" LANG=C.UTF-8 python3 qa/preflight.py "$original"
env -i HOME="$HOME" PATH="$exec_path" LANG=C.UTF-8 bash -euo pipefail -s -- "$lab" <<'BUILD'
lab=$1
npm ci --ignore-scripts --omit=optional --no-audit --no-fund
node_modules/.bin/tsc
node --test qa/*.test.mjs
(cd gateway && go test ./... && go vet ./...)
# Bind both halves to this exact disposable home. Never use occ_lab here.
sed -i "s|const pairHome = '';|const pairHome = '$lab/home';|" dist/linux.js
grep -Fq "const pairHome = '$lab/home';" dist/linux.js
(cd gateway && go build -trimpath -ldflags "-X main.pairHome=$lab/home" -o ../dist/gateway .)
mkdir -p "$lab/node_modules/.bin"
ln -s "$lab/src" "$lab/node_modules/openccmodels"
chmod 700 dist/cli.js
ln -s "$lab/src/dist/cli.js" "$lab/node_modules/.bin/openccmodels"
BUILD
# Reserve the profile before the original CLI signs in. Setup reuses this directory.
profile="$HOME/.local/share/openccmodels-claude"
mkdir -p "$profile"
printf '1\n' > "$profile/.openccmodels-profile"
# After handoff, the private operator owns retirement and guest destruction.
trap - EXIT
cd "$lab/admin"
echo 'After private handoff use claude auth login --claudeai first, then npx --offline openccmodels setup. Confirm spending before inference.'
env -i HOME="$HOME" CLAUDE_CONFIG_DIR="$profile" PATH="$HOME/.local/bin:$lab/original/node_modules/.bin:$exec_path" \
  LANG=C.UTF-8 TERM=xterm-256color HISTFILE=/dev/null CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 \
  DISABLE_AUTOUPDATER=1 bash --noprofile --norc +h -i
