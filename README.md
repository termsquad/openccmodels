# OpenCCModels

**Your favorite models, in Claude Code.**

[OpenCCModels](https://github.com/termsquad/openccmodels) is an experimental local extension for the original Claude Code CLI. One Go process routes Messages requests. A TypeScript installer configures the native model picker, a local mod and a compact status line.

**Private Linux x64 preview.** The npm package is unpublished. The preview can reach Anthropic and CheaperInference. Use an isolated test account and a trusted local archive. Command Code is available only in the mock suite. The [live test report](https://github.com/termsquad/openccmodels/blob/feat/linux-mvp/docs/validation/readiness/README.md) covers a separate validation build. Subscription support through a local gateway and contractual authorization remain unconfirmed.

## Install the preview

The preview targets native Linux x64 and Claude Code 2.1.354. It requires Node.js 22.15+ on the 22.x line or Node.js 24+, npm, OpenSSL, socat and Bubblewrap with working unprivileged user and network namespaces. The archive includes the Go gateway and compiled CLI. Installation needs no compiler, administrator privileges or TermSquad account.

Use an unprivileged account with its real home at `/home/<user>`, swap disabled, no session bus or runtime directory variables, and no inherited provider credentials or overrides. The tested profile uses memory-only keys. Setup refuses incompatible environments. Do not disable host security controls to make a workstation eligible.

`~/.local/bin` must precede the original Claude Code directory on PATH. The names `claude` and `occ` there must be free. Setup stops if either is occupied, including when the original Claude Code installer uses that location. Do not move or replace a working binary for this test.

Until publication, use the local archive in an empty directory outside your projects. Keep the archive for removal. Replace the sample path with its absolute path.

```sh
npm_config_omit=optional npm_config_ignore_scripts=true npx --yes --package=/path/to/openccmodels-0.1.0-experimental.0.tgz openccmodels setup
```

Alternatively, install the preview locally to use the shorter commands. Keep this directory for removal.

```sh
mkdir -p ~/openccmodels-preview
cd ~/openccmodels-preview
npm install --omit=optional --ignore-scripts /path/to/openccmodels-0.1.0-experimental.0.tgz
npx openccmodels setup
```

Use the short commands only from the directory with the local installation while unpublished. Both paths need npm dependencies or a populated npm cache. Open a new terminal in your test project, verify that `command -v claude` resolves to `~/.local/bin/claude`, then run `claude`. The launcher replaces itself with the original executable. Setup installs removable links and a local marketplace plugin.

OpenCCModels selects a dedicated Claude Code profile for its own processes. The default profile has its own history and login. Use Claude Code's official subscription sign-in in the new profile. No Anthropic API key is required. Never export the dedicated profile globally. In a synthetic test the original executable created an empty `~/.claude/daemon.json` object. Settings and history stayed intact.

Use the interactive picker for provider changes. Only a verified fresh start can introduce a new ID. **Forks and branches are unsupported.** Claude Code may create a local copy, but the gateway blocks inference for it. Resume the original conversation by ID or start a fresh `claude` session. A missing startup hook, a new ID after `/clear`, or a gateway restart before the first binding can also require a fresh session.

**Returning to Claude.** Select Claude in `/model` and continue the conversation. Some external models produce reasoning without the [signature Claude requires](https://platform.claude.com/docs/en/build-with-claude/thinking-troubleshooting). OpenCCModels automatically omits those blocks from completed turns only in the copy sent to Claude. Saved history, visible replies, signed blocks and tool exchanges stay intact.

If omitting a block would empty a message or change an unfinished tool turn, the gateway stops before sending the request. Continue with the previous provider or start a new Claude conversation in those cases. A blocked session can leave uninstall pending.

### Connect a provider

Setup opens the provider menu. You can press Enter to skip it. To add another provider or update a key later, run **`occ`** in a private terminal. No arguments are needed.

1. Type a provider number or name, such as `1` or `CheaperInference`. Names are case-insensitive. Claude Code manages the native subscription separately.
2. At `API key (hidden)`, enter the provider key and press Enter. In the offline fixture, use synthetic keys only. An empty entry leaves the current key unchanged.
3. After the catalog loads, use `/model` in Claude Code. The menu closes after one connection.

Never pass keys on the command line or paste them into Claude Code. Memory-only credentials disappear when the gateway exits. Run `occ` to reconnect.

### Inside Claude Code

Setup asks before replacing an existing status line.

**Tool approvals.** In a live DeepSeek session through CheaperInference, Claude Code warned that its server-side Auto Mode check was unavailable. Actions requiring that check may prompt for approval even when the footer says Auto Mode is on. Review each prompt. The [Auto mode server row in `/status`](https://code.claude.com/docs/en/llm-gateway-protocol#debug-auto-mode-checks) shows whether the check reaches the session.

| Command | Behavior |
| --- | --- |
| `/model` | Select a native model or any compatible model from a connected provider |
| `/providers` | Choose a provider by name, see its status and model count, then choose an action |
| `/providers connect ci` | Show instructions for connecting or rotating a key |
| `/providers refresh ci` | Refresh the catalog immediately |
| `/providers disable ci` or `/providers enable ci` | Suspend or revalidate CheaperInference |
| `/providers disconnect ci` | Forget the credential and remove its rows |
| `/status-line off` or `/status-line on` | Restore the previous status line or enable the compact display |

In `/providers`, use the arrow keys and Enter. **Connect** and **Update API key** guide you to `occ` in a separate terminal. **Disable** keeps the key and removes the models from the picker. **Disconnect** asks before forgetting the key in the menu. The explicit `/providers disconnect ci` shortcut acts immediately. Press Esc to leave a prompt.

Each eligible catalog ID gets its own row in `/model`. For example, the offline pair fixture lists `CheaperInference · shared`, `CheaperInference · lab-coder` and `CheaperInference · lab-reasoner`. Duplicate IDs within a provider are collapsed. The same ID at two providers stays separate. Catalogs refresh on demand after 24 hours or immediately with **Refresh models**. Switching providers can share previous instructions, files, tool results and messages with the provider.

The speed bar shows approximate output tokens per second for the last completed stream. Each full block (`█`) represents 50 TPS. The next cell uses the terminal's text color at different densities. At 75 TPS, one block is full and the next is half shaded (`▒`). A darker shade (`▓`) marks a nearly full block. The bar fills at 500 TPS and the number continues above it.

```text
CheaperInference · lab-coder · █▒░░░░░░░░ ~75 TPS · 80% cache · 1250 tokens in / 320 tokens out
```

The gateway divides the provider's [cumulative output count](https://platform.claude.com/docs/en/build-with-claude/streaming) by the time from `message_start` to the final usage delta. This measures delivery at the gateway and can include network delays. It excludes time before the stream and tool execution between requests. A read-only local lookup retrieves the latest in-memory sample for the session and model. The bar stays hidden for incomplete streams, content deltas spanning less than 250 ms, or a token count that differs from Claude Code's.

Cache and input/output counts come from [Claude Code's local status fields](https://code.claude.com/docs/en/statusline#context-window-fields) for the latest response. Input includes cache reads and writes. Missing or invalid counts hide the pair.

## Safe removal

Close other sessions first. If you used the archive directly, repeat its setup command with `uninstall` in place of `setup`. For a local installation, run `npx openccmodels uninstall` from the preview installation directory.

The gateway freezes routing during the review. Choose `pending` to leave the freeze in place or `cancel` to resume normal service. For each affected conversation, explicitly consent before continuing with Claude. The next message is yours to write. A switch may share prior context with Anthropic and incur charges. Deferred, unreadable or uncertain sessions can prevent removal. Never remove the routing settings by hand to bypass a pending migration. Only after successful removal of a local installation, run `npm uninstall openccmodels` in the same directory to remove the local package.

Uninstall retains the separate Claude Code profile and its history in `~/.local/share/openccmodels-claude`. It does not merge conversations into the default profile. A blocked child containing external history can leave removal pending. This build has no automatic way to migrate an unverified child.

## Development

Build the private archive on Linux with Node.js, npm and Go 1.22 or later. Run `npm ci --omit=optional --ignore-scripts` followed by `npm run pack:linux`. The pack command compiles fresh binaries in a temporary directory, includes the plugin and MIT license, and writes the archive in the project root. Both manifests keep publication disabled. The ordinary `npm run build` output stays inactive. Do not use a raw root-level `npm pack` as a release candidate.

The installation command stays `npx openccmodels setup` across the roadmap. The only runtime exercised here is an isolated Linux x86-64 guest.

| Order | Target | Status |
| --- | --- | --- |
| 1 | Linux x64 | Private preview, isolated testing only |
| 2 | macOS | Go cross-compilation only |
| 3 | Windows with WSL2 | Detected separately, activation blocked |
| 4 | Native Windows | Go cross-compilation only |

The product has no TermSquad runtime dependency. The test harness is for isolated TermSquad guest snapshots only. It downloads the pinned official CLI and test dependencies, then confines the interactive run to loopback. Guest preparation uses elevated privileges for the network namespace and lab dependencies. The product runs unprivileged.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh package
termsquad sandbox run --artifact export -- bash qa/run.sh
termsquad sandbox run --artifact export -- bash qa/run.sh pair
termsquad sandbox run --artifact export -- bash qa/run.sh launcher
termsquad sandbox run --artifact export -- bash qa/run.sh profiles
termsquad sandbox run --artifact export -- bash qa/run.sh retirement
```

Read [the implementation report](docs/mvp.md) for reproduction details, scope, limitations and the evidence files. Original [feasibility reports](docs/validation/) and [experiment sources](experiments/) are preserved. [MIT license](LICENSE).
