#!/usr/bin/env bash
# TermSquad Remote Sandbox only. Do not run in a local checkout.
set -euo pipefail
umask 077
test ! -e .git && test ! -e "$HOME/.claude" && test ! -e "$HOME/.claude.json" || exit 2
test -z "${ANTHROPIC_API_KEY-}${ANTHROPIC_AUTH_TOKEN-}${CLAUDE_CODE_OAUTH_TOKEN-}" || exit 2
export root="$PWD" revision=06f363b3a8a2c6b697b38e352d9834a7a2d8ee53
mkdir -p export/experiments/nexus
cp experiments/nexus/{run.sh,probe.py,settings.mjs} export/experiments/nexus/
work=$(mktemp -d)
export work HOME="$work/home"
mkdir "$HOME" "$work/project"
git init -q "$work/nexus"
git -C "$work/nexus" fetch -q --depth 1 https://github.com/fw-ai-external/nexus-cli "$revision"
git -C "$work/nexus" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$work/nexus" rev-parse HEAD)" = "$revision"
npm install --prefix "$work/cli" --no-audit --no-fund --fetch-retries=1 @anthropic-ai/claude-code@2.1.354
cd "$work/nexus/packages/setup-cli"
npm ci --ignore-scripts --no-audit --no-fund
export PATH="$work/cli/node_modules/.bin:$PATH"
unshare -Urn bash -eu -o pipefail -c 'ip link set lo up
test "$(ip -o link | wc -l)" = 1
test -z "$(ip route)"
test "$(claude --version)" = "2.1.354 (Claude Code)"
exec bash -eu -o pipefail -s' <<'OFFLINE'
node --import ./test/global-setup.mjs --test --test-reporter=spec test/harnesses/claude/claude-{auth-matrix,settings-model-picker,model-picker-precedence,native-slot-sentinel,key-helper}.test.mjs > "$work/upstream.log"
grep -E '^ℹ (tests|suites|pass|fail|skipped|cancelled|todo) [0-9]+$' "$work/upstream.log" | tee "$root/export/upstream.txt"
node --input-type=module < "$root/experiments/nexus/settings.mjs"
cd "$work/project"
export IS_DEMO=1 TERM=xterm-256color CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
python3 -B "$root/experiments/nexus/probe.py"
OFFLINE
