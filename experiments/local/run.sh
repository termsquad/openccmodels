#!/bin/bash
# TermSquad disposable snapshots only. No local execution or inherited credentials.
set -euo pipefail
test ! -e .git && test ! -e "$HOME/.claude" && test ! -e "$HOME/.claude.json" || exit 2
test -z "${ANTHROPIC_API_KEY-}${ANTHROPIC_AUTH_TOKEN-}${CLAUDE_CODE_OAUTH_TOKEN-}" || exit 2
umask 077
mkdir export
lab=$(mktemp -d /tmp/occ.XXXXXXXX)
trap 'sudo -n rm -rf -- "$lab"' EXIT
cp experiments/local/{run.sh,measure.py,terminal.py} "$lab/"
cp -r experiments/local/ui "$lab/"
mkdir -p export/source
cp -r "$lab"/{*.py,*.sh,ui} export/source/
npm install --prefix "$lab/cli" --no-audit --no-fund --fetch-retries=1 @anthropic-ai/claude-code@2.1.354
cp -L "$lab/cli/node_modules/.bin/claude" "$lab/claude"

cp experiments/local/gateway.{go,mts} "$lab/"
chmod 644 "$lab/gateway.mts"
install_go() (
set -e
cd "$lab"
for p in golang-1.22-src golang-1.22-go; do
  pkg=$(apt-cache show "$p")
  rel=$(awk '/^Filename: /{print $2;exit}' <<<"$pkg")
  sha=$(awk '/^SHA256: /{print $2;exit}' <<<"$pkg")
  curl -fsSL "https://archive.ubuntu.com/ubuntu/$rel" -o "$p.deb"
  echo "$sha  $p.deb" | sha256sum -c -
  dpkg-deb -x "$p.deb" toolchain
done
export GOROOT="$lab/toolchain/usr/lib/go-1.22"
"$GOROOT/bin/go" version
if test -f "$lab/gateway.go"; then
  "$GOROOT/bin/gofmt" -w "$lab/gateway.go"
  GOCACHE="$lab/cache" GOPROXY=off CGO_ENABLED=0 "$GOROOT/bin/go" build -trimpath -o "$lab/compiled" "$lab/gateway.go"
fi
)

install_go
chmod 755 "$lab/compiled"
cp "$lab"/gateway.{go,mts} export/source/
sudo -n unshare -n bash -eu -c '
ip link set lo up
test "$(ip -o link | wc -l)" = 1
test -z "$(ip route)"
cd "$1"
chown root:root .
chmod 755 . claude
mkdir private home project
chown 61001:61001 private
chown -R 61002:61002 home project ui
chmod 700 private home
chmod -R a+rX ui
chmod 755 project
# Ephemeral service and client identities. No certificate touches host trust stores.
for name in service client other; do
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 1 \
    -subj /CN=localhost -addext subjectAltName=IP:127.0.0.1,DNS:localhost \
    -keyout "$name.key" -out "$name.crt" 2>/dev/null
  chmod 644 "$name.crt"
done
chown 61001:61001 service.key
chown 61002:61002 client.key
chmod 400 *.key
chmod 644 terminal.py
ulimit -c 0
exec env -i PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 python3 -Bu measure.py
' _ "$lab" || rc=$?
if test -f "$lab/results.json"; then sudo -n cat "$lab/results.json" > export/results.json; fi
exit "${rc:-0}"
