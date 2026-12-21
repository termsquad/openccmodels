set -euo pipefail
umask 077
# Only accept the disposable, filtered snapshot. Never run in a checkout.
test ! -e .git && test ! -e "$HOME/.claude" && test ! -e "$HOME/.claude.json" || exit 2
test -z "${ANTHROPIC_API_KEY-}${ANTHROPIC_AUTH_TOKEN-}${CLAUDE_CODE_OAUTH_TOKEN-}" || exit 2
mkdir -p export/spike/{.claude-plugin,hooks} export/tests
cp spike/.claude-plugin/plugin.json export/spike/.claude-plugin/
cp spike/hooks/{hooks.json,register.ts} export/spike/hooks/
cp spike/README.md export/spike/
cp tests/{mock_server.py,run.sh,spike.py,terminal.py} export/tests/
work=$(mktemp -d)
export HOME="$work/home" CLAUDE_CONFIG_DIR="$work/home/.claude"
mkdir -p "$HOME" "$work/project"
npm install --prefix "$work" --no-fund --no-audit --fetch-retries=1 @anthropic-ai/claude-code@2.1.353
cp -R export/spike "$work/spike"
export PATH="$work/node_modules/.bin:$PATH"
export root="$PWD" work
unshare -Urn bash -eu -c 'ip link set lo up
test "$(ls /sys/class/net)" = lo || test "$(ip -o link | wc -l)" = 1
test -z "$(ip route)"
cd "$work/project"
test "$(claude --version)" = "2.1.353 (Claude Code)"
echo "Isolated Claude Code 2.1.353"
exec bash -eu -s' <<'ISOLATED'
export ANTHROPIC_BASE_URL=http://127.0.0.1:18381 ANTHROPIC_API_KEY=mock-native-only TERM=xterm-256color
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_AUTOUPDATER=1
export IS_DEMO=1
claude plugin validate "$work/spike" > "$work/validation.txt" || { cat "$work/validation.txt"; exit 1; }
grep -E 'error TS|Validation passed' "$work/validation.txt" || :
python3 -B "$root/export/tests/spike.py"
ISOLATED
