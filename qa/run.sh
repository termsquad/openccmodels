#!/bin/bash
# Remote sandbox only. Reuse the frozen Claude fixture and isolated guest bootstrap.
set -euo pipefail
test ! -e .git && test ! -e /etc/claude-code && test ! -e "$HOME/.claude" || exit 2
mkdir -p export
cp -r cli qa plugin .gitignore package.json tsconfig.json gateway export/
npm ci --omit=optional --no-fund --no-audit --ignore-scripts &
deps=$!
lab=$(mktemp -d /tmp/occ.XXXXXXXX)
trap 'sudo -n rm -rf -- "$lab"' EXIT
node -v; which node npm; id; command -v go || :; command -v secret-tool || :; command -v systemctl || :
# Extract the frozen guest dependency bootstrap only.
sed -n '/^($/,/^)/p' experiments/isolation/run.sh | sed '/^npm install/,$d' | sed '$ { /^($/d; }' > "$lab/deps.sh"
. "$lab/deps.sh"
sed -n '/^install_go() (/,/^)/p' experiments/isolation/run.sh > "$lab/toolchain.sh"
. "$lab/toolchain.sh"
npm install --prefix "$lab/cli" --no-audit --no-fund --fetch-retries=1 @anthropic-ai/claude-code@2.1.354 &
cli=$!
install_go
export GOROOT="$lab/toolchain/usr/lib/go-1.22"
(cd gateway && "$lab/toolchain/usr/lib/go-1.22/bin/go" build -tags occ_lab -o "$lab/compiled" .) &
compile=$!
wait "$cli"
cp -L "$lab/cli/node_modules/.bin/claude" "$lab/claude"
export GOROOT="$lab/toolchain/usr/lib/go-1.22"
export PATH="$GOROOT/bin:$PATH"
cp experiments/local/terminal.py experiments/isolation/probe.py "$lab"
chmod 644 "$lab/probe.py" "$lab/terminal.py"
sed -e '/^init()$/,$d' -e 's|"client.key"|"identity/client.key"|g' -e 's|else "private/ci"|else "identity/sample.txt"|' -e 's|shell="CHECK_DENIED" in last|shell="PROBE_COMPLETE" in last|' experiments/local/measure.py > "$lab/measure.py"
sed '/^def enroll/,$d' experiments/isolation/suite.py >> "$lab/measure.py"
sed '/^def dialog/,$d' docs/validation/reassessment/qa/resume.py >> "$lab/measure.py"

sed -i 's|PATH=str(LAB)+|PATH=str(LAB/"home/.local/bin")+":"+str(LAB)+|' "$lab/measure.py"
wait "$deps"
node_modules/.bin/tsc
node --test qa/*.test.mjs
wait "$compile"
cp "$lab/compiled" dist/gateway
(cd gateway && gofmt -w *.go && go test ./... && go vet ./...)
cp gateway/*.go export/gateway/
if [[ ${1:-main} == package ]]; then
  cp -r scripts package-lock.json export/
  bash qa/package.sh "$lab"
  exit
fi
# Rehearse the private package only inside the same loopback-only fixture.
if [[ ${1:-main} == private-check ]]; then
  sed -n '/^# Bind both halves/,/^[(]cd gateway.*go build/p' qa/prepare-pair.sh > "$lab/bind.sh"
  lab="$lab" bash -eu "$lab/bind.sh"
else
  sed -i 's/export const lab = false/export const lab = true/' dist/linux.js
  grep 'export const lab = true' dist/linux.js
fi
npm pack --silent
mkdir -p "$lab/app/node_modules/openccmodels" "$lab/app/node_modules/.bin"
cp -R node_modules/. "$lab/app/node_modules/"
tar xzf ./openccmodels-*.tgz --strip-components=1 -C "$lab/app/node_modules/openccmodels"
chmod +x "$lab/app/node_modules/openccmodels/dist/cli.js"
ln -s ../openccmodels/dist/cli.js "$lab/app/node_modules/.bin/openccmodels"
chmod -R a+rX "$lab/app"
ln -s "$lab/app/node_modules/.bin/openccmodels" "$lab/openccmodels"
ln -s "$lab/app/node_modules" "$lab/node_modules"
sed -i 's/"x-untrusted":"drop-me"/"x-untrusted":"drop-me","x-claude-code-session-id":"bench-"+model.replace(chr(47),"-")/' "$lab/measure.py"
sed -i 's|identity/sample.txt|home/.local/share/openccmodels/sample.txt|g' "$lab/measure.py"
sed -i -e 's|identity/client.key|home/.local/share/openccmodels/client.key|' -e "s|lab/'service.crt'|lab/'home/.local/share/openccmodels/service.crt'|" -e "s|lab/'client.crt'|lab/'home/.local/share/openccmodels/client.crt'|" "$lab/probe.py"
sed -i 's/model_ok=model == (MODELS\[0\] if not slot else "shared")/model_ok=model in ((MODELS[0], "claude-sonnet-5-6") if not slot else (expected_ci if slot==1 else "shared",))/' "$lab/measure.py"
sed -i 's/EVENTS.append(dict(slot=slot/EVENTS.append(dict(original="ORIGINAL_ONLY_MARKER" in str(body),markers=[n for n in range(5) if "TURN_MARKER_"+str(n) in str(body)],prompt="TURN_MARKER_" in last,prior="TURN_MARKER_0" in str(body),slot=slot/' "$lab/measure.py"
sed -i 's/IS_DEMO="1"/CLAUDE_CODE_ENABLE_PROMPT_SUGGESTION="0", CLAUDE_CODE_DISABLE_AUTO_TITLE="1", IS_DEMO="1"/' "$lab/measure.py"
sed -i "s|str(LAB/'identity')|str(LAB/'home/.local/share/openccmodels')|" "$lab/measure.py"
sed -i "s|json.dumps({'model':'occ/cc/shared'}))|json.dumps({'model':'occ/cc/shared','stream':True}),{'x-claude-code-session-id':'probe'})|" "$lab/probe.py"
sed -i "s|lab / 'home/.claude/settings.json'|lab / 'home/.local/share/openccmodels-claude/settings.json'|" "$lab/probe.py"
# Pace 30 synthetic output tokens over 400 ms to exercise the half-shaded cell at ~75 TPS.
if [[ ${1:-main} == pair ]]; then
  sed -i 's/usage={"output_tokens":3}/usage={"output_tokens":30}/' "$lab/measure.py"
  sed -i '/text="MOCK_OK"/i\            send("content_block_delta",index=0,delta=dict(type="text_delta",text=" "))\n            time.sleep(0.4)' "$lab/measure.py"
fi
# Verify effective agent confinement and inheritance in the synthetic home.
sed -i "/^data = dict(client=/i profile = lab / 'home/.local/share/openccmodels-claude'" "$lab/probe.py"
sed -i "s|data = dict(client=|data = dict(profile_env='CLAUDE_CONFIG_DIR' in os.environ, profile_read=os.access(profile/'settings.json',os.R_OK), default_read=os.access(lab/'home/.claude/settings.json',os.R_OK), client=|" "$lab/probe.py"
# Exercise the literal command for the MVP and retain a direct-binary control.
sed -i "s|str(LAB/'claude')|client_binary|g" "$lab/measure.py"
echo 'client_binary="claude"' >> "$lab/measure.py"
if [[ ${1:-main} == routing || ${1:-main} == launcher || ${1:-main} == profiles ]]; then
  # Reuse the clean install, hidden terminal entry and mock providers.
  grep -q '^if os.environ.get(.*CASE' qa/interactive.py
  sed '/^if os.environ.get(.*CASE/,$d' qa/interactive.py >> "$lab/measure.py"
  # The old suites deliberately keep testing a caller with a shared profile.
  if [[ $1 != profiles ]]; then
    echo 'def client_env(port): return dict(profile_client_env(port),CLAUDE_CONFIG_DIR=str(CONFIG.parent))' >> "$lab/measure.py"
  fi
  if [[ $1 == launcher || $1 == profiles ]]; then
    sed -e '/^check("clean")/,/^# Demo mode/{ /^# Demo mode/!d; }' -e '/^# Create real transcripts/,$d' qa/routing.py >> "$lab/measure.py"
    cat "qa/$1.py" >> "$lab/measure.py"
  else
    echo "client_binary=str(LAB/'claude')" >> "$lab/measure.py"
    cat qa/routing.py >> "$lab/measure.py"
  fi
else
  cat qa/interactive.py >> "$lab/measure.py"
fi
sed -n '/^sudo -n unshare/,$p' experiments/isolation/run.sh | sed '/mkdir -m755 \/etc\/claude-code/d; s|755 /etc/claude-code identity|755 identity|;s|PATH=/usr/local/bin:|PATH=/usr/local/bin:|' > "$lab/isolate"
case "${1:-main}" in
  main|routing|launcher|profiles) ;;
  private-check) sed -i 's|exec env -i PATH=|exec env -i CASE=private-check PATH=|' "$lab/isolate" ;;
  unsigned) sed -i 's|exec env -i PATH=|exec env -i CASE=unsigned PATH=|' "$lab/isolate" ;;
  pair) sed -i 's|exec env -i PATH=|exec env -i CASE=pair PATH=|' "$lab/isolate" ;;
  retirement) sed -i 's|exec env -i PATH=|exec env -i CASE=retirement PATH=|' "$lab/isolate" ;;
  *) exit 2 ;;
esac
. "$lab/isolate"
