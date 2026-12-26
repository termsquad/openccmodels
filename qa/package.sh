#!/bin/bash
# Called only by qa/run.sh in a disposable guest. Use real npm installation.
set -euo pipefail
lab=$1
[[ ! -e .git && "$lab" =~ ^/tmp/occ\.[a-zA-Z0-9]+$ && -x "$lab/claude" ]] || exit 2
npm run pack:linux
tarball="openccmodels-$(node -p "require('./package.json').version").tgz"
cp "$tarball" export/
sha256sum "$tarball" > export/SHA256SUMS
cp "$tarball" "$lab/"
mkdir "$lab/consumer"
npm install --prefix "$lab/consumer" --omit=optional --ignore-scripts --no-audit --no-fund --cache "$lab/cache" "$PWD/$tarball"
du -sh "$lab/consumer/node_modules"
mkdir "$lab/standalone"
cp qa/package.py "$lab/"
chmod 755 "$lab" "$lab/claude"
# Mount an empty account home and isolate all network traffic before setup.
sudo -n unshare -n -m bash -eu -c '
  ip link set lo up
  cd "$1/consumer"
  mount -t tmpfs -o "mode=700,uid=$2,gid=$3" tmpfs "$4"
  exec setpriv --reuid="$2" --regid="$3" --clear-groups env -i HOME="$4" PATH="$4/.local/bin:$1:/usr/local/bin:/usr/bin:/bin" LANG=C.UTF-8 TERM=xterm-256color npm_config_cache="$1/cache" npm_config_offline=true npm_config_omit=optional npm_config_ignore_scripts=true DISABLE_AUTOUPDATER=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 python3 -B ../package.py
' _ "$lab" "$(id -u)" "$(id -g)" "$(getent passwd "$(id -u)" | cut -d: -f6)"
