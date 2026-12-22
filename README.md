# OpenCCModels

**Your favorite models, in Claude Code.**

[OpenCCModels](https://github.com/termsquad/openccmodels) is an experimental local extension for the original Claude Code CLI. One Go process routes Messages requests. A TypeScript installer configures the native model picker, a local mod and a compact status line.

**Offline prototype. Do not use real credentials.** The default build refuses activation. The [independent profile](docs/validation/profiles/README.md) keeps conversations out of the default CLI's ordinary resume paths. Forks and branches inside that profile can still send earlier context to a different provider when project settings change.

## Intended workflow

The npm package is private and unpublished. These commands describe the interface exercised with a local package in disposable test profiles. Do not fetch a package of this name from the public registry.

```sh
npx openccmodels setup
claude
```

The offline Linux fixture requires Node with `process.execve` (22.15+ on Node 22) and a free `~/.local/bin/claude` earlier on PATH than the original CLI. Setup installs a removable link in that directory and a local marketplace plugin. The launcher replaces itself with the original executable.

OpenCCModels selects a dedicated Claude Code profile for its own processes. The default profile has its own history and login. A two-byte change involving its daemon metadata remains unexplained. A real user would sign in again using Claude Code's official procedure. The offline fixture uses only synthetic identities. Never export the dedicated directory globally.

Use the interactive picker for provider changes. The gateway rejects provider changes on a bound session ID. This check does not carry over to new IDs. Setup asks before replacing an existing status line. Enter provider keys only at the hidden prompt in an independent terminal. The test runner supplies random synthetic values. With no compatible keyring, credentials disappear when the gateway exits. Run setup again to reconnect.

| Command | Behavior |
| --- | --- |
| `/model` | Select a native model or a provider-qualified row in Claude Code's picker |
| `/providers` | View connections and credential setup instructions |
| `/providers connect ci` | Show instructions for connecting or rotating a key |
| `/providers refresh ci` | Refresh the catalog immediately |
| `/providers disable cc` or `/providers enable cc` | Suspend or revalidate a provider |
| `/providers disconnect cc` | Forget the credential and remove its rows |
| `/status-line off` or `/status-line on` | Restore the previous status line or enable the compact display |

Switching providers can share previous instructions, files, tool results and messages with the provider. The status line reads Claude Code's local status input and shows available context usage, cache reads and output tokens. Unknown prices and throughput are omitted.

## Safe removal

Run `npx openccmodels uninstall` from the local package. Close other sessions first. The gateway freezes routing during the review. Choose `pending` to leave the freeze in place or `cancel` to resume normal service. For each affected conversation, explicitly consent before continuing with Claude. The next message is yours to write. A switch may share prior context with Anthropic and incur charges. Deferred, unreadable or uncertain sessions can prevent removal. Never remove the routing settings by hand to bypass a pending migration.

Uninstall retains the separate Claude Code profile and its history in `~/.local/share/openccmodels-claude`. It does not merge conversations into the default profile.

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
termsquad sandbox run --artifact export -- bash qa/run.sh launcher
termsquad sandbox run --artifact export -- bash qa/run.sh profiles
termsquad sandbox run --artifact export -- bash qa/run.sh retirement
```

Read [the implementation report](docs/mvp.md) for reproduction details, scope, limitations and the evidence files. Original [feasibility reports](docs/validation/) and [experiment sources](experiments/) are preserved. [MIT license](LICENSE).
