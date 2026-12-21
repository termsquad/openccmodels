#!/bin/bash
# Remote TermSquad snapshot only. Never invoke on a real machine.
set -euo pipefail
test ! -e .git && test ! -e /etc/claude-code && test ! -e "$HOME/.claude" && test ! -e "$HOME/.claude.json" || exit 2
test -z "${ANTHROPIC_API_KEY-}${ANTHROPIC_AUTH_TOKEN-}${CLAUDE_CODE_OAUTH_TOKEN-}" || exit 2
umask 077
mkdir export
lab=$(mktemp -d /tmp/occ.XXXXXXXX)
trap 'sudo -n rm -rf -- "$lab"' EXIT
(
cd "$lab"
for p in bubblewrap libwrap0 socat; do
  pkg=$(apt-cache show "$p")
  rel=$(awk '/^Filename: /{print $2;exit}' <<<"$pkg")
  sha=$(awk '/^SHA256: /{print $2;exit}' <<<"$pkg")
  curl --retry 2 -fsSL "https://archive.ubuntu.com/ubuntu/$rel" -o "$p.deb"
  echo "$sha  $p.deb" | sha256sum -c -
  dpkg-deb -x "$p.deb" deps
done
# Only inside this disposable guest. Do not replace existing binaries or policy.
for f in bwrap socat; do
  test ! -e "/usr/local/bin/$f"
  sudo -n install -m755 "deps/usr/bin/$f" "/usr/local/bin/$f"
done
if ldd /usr/local/bin/socat | grep -q 'libwrap.so.0 => not found'; then
  test ! -e /usr/local/lib/libwrap.so.0
  sudo -n install -m644 "$(find deps -type f -name 'libwrap.so.*' -print -quit)" /usr/local/lib/libwrap.so.0
  sudo -n ldconfig
fi
socat -V | head -2 || true
bwrap --version
)

cp experiments/local/terminal.py "$lab/"
# Load only the frozen spike 3 fixture definitions. No edits to that spike.
sed -e '/^init()$/,$d' -e 's|"client.key"|"identity/client.key"|g' \
    -e 's|else "private/ci"|else "identity/sample.txt"|' \
    -e 's|shell="CHECK_DENIED" in last|shell="PROBE_COMPLETE" in last|' experiments/local/measure.py > "$lab/measure.py"
cp experiments/isolation/probe.py "$lab/"
cat experiments/isolation/suite.py >> "$lab/measure.py"
cp -r experiments/isolation export/source
(
npm install --prefix "$lab/cli" --no-audit --no-fund --fetch-retries=1 @anthropic-ai/claude-code@2.1.354
cp -L "$lab/cli/node_modules/.bin/claude" "$lab/claude"
) &
cli_install=$!

cp experiments/local/gateway.go "$lab/"
chmod 644 "$lab/probe.py"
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
wait "$cli_install"
chmod 755 "$lab/compiled"

sudo -n unshare -n -m bash -eu -c '
ip link set lo up
test "$(ip -o link | wc -l)" = 1
test -z "$(ip route)"
cd "$1"
chown root:root .
chmod 755 . claude
mkdir private home project
chown 61001:61001 private
chown -R 61002:61002 home project
chmod 700 private home
mkdir -m755 /etc/claude-code
mkdir -m755 identity
printf "fixture content" >identity/sample.txt
chmod 644 identity/sample.txt
chmod 755 /etc/claude-code identity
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
mv client.key identity/client.key
chmod 644 terminal.py
ulimit -c 0
exec env -i PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 python3 -Bu measure.py
' _ "$lab" || rc=$?
if test -f "$lab/results.json"; then sudo -n cat "$lab/results.json" > export/results.json; fi
exit "${rc:-0}"
