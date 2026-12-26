# OpenCCModels

**Your favorite models, in Claude Code.**

[OpenCCModels](https://github.com/termsquad/openccmodels) is an experimental local extension for the original Claude Code CLI. One Go process routes Messages requests. A TypeScript installer configures the native model picker, a local mod and a compact status line.

**Offline prototype. Do not use real credentials.** The default build refuses activation. See the [Claude and CheaperInference readiness checks](docs/validation/readiness/README.md) and [MVP assessment](docs/validation/admission/README.md) for session safeguards and remaining limits.

## Intended workflow

The npm package is private and unpublished. These commands describe the interface exercised with a local package in disposable test profiles. Do not fetch a package of this name from the public registry.

```sh
npx openccmodels setup
claude
```

The offline Linux fixture requires Node with `process.execve` (22.15+ on Node 22) and `~/.local/bin` earlier on PATH than the original CLI. Setup installs removable links for `claude` and `occ` in that directory and a local marketplace plugin. It stops if either path is already occupied. The Claude launcher replaces itself with the original executable.

OpenCCModels selects a dedicated Claude Code profile for its own processes. The default profile has its own history and login. In the synthetic test the original Claude Code executable created an empty `~/.claude/daemon.json` object. Settings and history stayed intact. A real user would sign in again using Claude Code's official procedure. The offline fixture uses only synthetic identities. Never export the dedicated directory globally.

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
| `/providers disable cc` or `/providers enable cc` | Suspend or revalidate a provider |
| `/providers disconnect cc` | Forget the credential and remove its rows |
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

Run `npx openccmodels uninstall` from the local package. Close other sessions first. The gateway freezes routing during the review. Choose `pending` to leave the freeze in place or `cancel` to resume normal service. For each affected conversation, explicitly consent before continuing with Claude. The next message is yours to write. A switch may share prior context with Anthropic and incur charges. Deferred, unreadable or uncertain sessions can prevent removal. Never remove the routing settings by hand to bypass a pending migration.

Uninstall retains the separate Claude Code profile and its history in `~/.local/share/openccmodels-claude`. It does not merge conversations into the default profile. A blocked child containing external history can leave removal pending. This build has no automatic way to migrate an unverified child.

## Development

The installation command stays `npx openccmodels setup` across the roadmap. The only runtime exercised here is an isolated Linux x86-64 guest.

| Order | Target | Status |
| --- | --- | --- |
| 1 | Linux | Offline tests only |
| 2 | macOS | Go cross-compilation only |
| 3 | Windows with WSL2 | Detected separately, activation blocked |
| 4 | Native Windows | Go cross-compilation only |

The product has no TermSquad runtime dependency. The test harness is for isolated TermSquad guest snapshots only. It downloads the pinned official CLI and test dependencies, then confines the interactive run to loopback. Guest preparation uses elevated privileges for the network namespace and lab dependencies. The product runs unprivileged.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh
termsquad sandbox run --artifact export -- bash qa/run.sh pair
termsquad sandbox run --artifact export -- bash qa/run.sh launcher
termsquad sandbox run --artifact export -- bash qa/run.sh profiles
termsquad sandbox run --artifact export -- bash qa/run.sh retirement
```

Read [the implementation report](docs/mvp.md) for reproduction details, scope, limitations and the evidence files. Original [feasibility reports](docs/validation/) and [experiment sources](experiments/) are preserved. [MIT license](LICENSE).
