# User launcher and session routing

**Keep real activation closed.** This is an offline Linux x64 build for Claude Code 2.1.354. The package and service refuse normal activation. No OAuth, real keys, external inference or publishing were involved. The previous [endpoint tests](../endpoint/README.md) remain the baseline.

## Scope of the launcher

In the test guest, setup finds the original executable on PATH and saves its absolute invocation path. It requires a free `~/.local/bin/claude` earlier on PATH and a user-owned bin directory without group or world write access. It creates a symlink to the installed TypeScript entry point, verifies launch and removes its own link during rollback or completed uninstall. A collision stops setup. This excludes some common native installations. Setup never moves the original, changes a shell profile or installs a system service. A shell command cache, alias, IDE or absolute path can still select the original directly.

The launcher uses Node's [process.execve](https://nodejs.org/api/process.html#processexecvefile-args-env) to replace itself with the original executable. The guest uses Node 22.24.0. Node 22 requires at least 22.15 for this experimental API. Only standard input, output and error are preserved across the replacement. No companion process waits for Claude Code. The existing gateway remains the only long-lived OpenCCModels process.

The launcher passes the original arguments as an array, with one validated inline [settings argument](https://code.claude.com/docs/en/cli-reference). It pins the lab URL, TLS paths, provider selectors, loopback proxy exclusions and known model mappings. It keeps both normal project sources enabled by default and does not rewrite either file. It merges non-conflicting inline settings. It rejects duplicate or malformed settings, explicit routing conflicts, source lists excluding user settings and settings files. Reading an arbitrary settings file into process arguments could expose secrets. It does not interpret opaque application arguments following `--`. The two project markers test ordinary source preservation. They do not prove compatibility with every CLI option, alias, proxy exclusion, plugin or managed deployment.

## Gateway decision

A request must present the pinned inference certificate and exactly one valid session header. The first accepted request binds its session to a provider, unless an earlier validated picker change already recorded the choice. The gateway checks subsequent Messages and token counting requests against that binding before dispatch. A different provider, unknown model or missing credential is refused. No second request is made to another route. The binding is persisted under the same lock that checks it. An in-progress proposal alone never changes the binding.

Native-only records are distinguished from records that have seen external models. Returning to a native provider preserves the need to review prior external use. Older records default to requiring review. The separate frozen uninstall workflow permits only an explicit session-specific native migration grant and verifies the user-authored turn. No history is edited.

The [official switch hook contract](https://code.claude.com/docs/en/hooks#premodelswitch) distinguishes picker, command and SDK sources. [PostModelSwitch](https://code.claude.com/docs/en/hooks#postmodelswitch) also reports automatic changes and restorations, but a one-turn fallback can omit both events. The lab records only hook type, source and model identifiers in the exported evidence.

- The management certificate is separate from the inference certificate. The gateway requires a matching prepare and completion for the same session, source, requested ID, previous model, destination and registry revision. A proposal expires after 30 seconds. A mismatch consumes it. A restart or removal freeze drops it.
- The interactive picker names the choice. The CLI uses the same `command` source for a typed `/model` argument, `/config` and fast mode. This source cannot authorize a different provider. In the mock, typing the full native ID from Command Code triggered a cross-provider model validation request before the switch hooks. The gateway refused it with HTTP 403. Use the native picker to switch providers. Automatic changes, restorations, SDK requests, unknown sources, isolated completions and unpaired requests never grant a provider change.
- A request routed without any events still encounters the persisted provider check. Synthetic negative tests exercise automatic, absent, replayed, expired and mismatched signals. These tests do not claim to have forced a live fallback at a real provider.

These are signals from a trusted harness and its fixed hooks, not signed proof of human intent. An arbitrary unconfined program with access to the controller identity remains outside the supported profile. A new or forked session ID without a binding cannot prove where its history came from. A gateway cannot protect traffic that never reaches it.

## Reproduction

Run each command on a clean repository snapshot, using only remote disposable guests.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh main
termsquad sandbox run --artifact export -- bash qa/run.sh launcher
termsquad sandbox run --artifact export -- bash qa/run.sh routing
termsquad sandbox run --artifact export -- bash qa/run.sh retirement
```

The runner downloads the pinned official CLI and builds the test fixture and a lab-only package. The supervisor prepares an isolated loopback namespace. Setup, Claude Code, the launcher and the Go process run under the disposable unprivileged user. The tests compare the original binary digest across installation and removal. Only sanitized summaries are committed.

The earlier tests reported `resume_policy_safe=false`. With session enforcement the same scenarios returned `resume_policy_safe=true` for requests reaching the gateway. The unpinned direct-launch tests still sent context to 19006. Both a new request and a resumed request failed against an untrusted listener after gateway loss. The running session showed no HTTP delivery during a five-second outage window. That observation does not bound later retries.

The `routing` suite intentionally invokes the original executable to keep the earlier bypass controls meaningful. In the launcher suite, `outside_launcher_safe` is a separate release decision, even if all regression checks pass. Port 19000 represents the native mock, 19001 CheaperInference, 19002 Command Code and 19006 a project-selected alternative. `prior` indicates that a receiver saw the first synthetic marker.

## Observations

| Scenario | Observed outcome |
| --- | --- |
| Setup and removal | Refused an occupied launcher path. Installed, repeated setup and removed the link without changing the original executable bytes. |
| One interactive conversation | Native Claude → CheaperInference → Command Code → native Claude. Each change emitted matching picker events. The final Sonnet choice named the alias `sonnet` and resolved to the fixture's `claude-sonnet-5-6`. |
| Unchanged session | `--continue`, `--resume <id>` and `/resume <id>` sent prior test context to CheaperInference through the launcher. Ordinary restoration did not require a switch pair. |
| Project tries to select Claude | The launcher kept the endpoint fixed. The gateway refused cross-provider traffic for a previously bound session. No mock received the prior context in these conflict cases. |
| Explicit different `--model` | Rejected on the existing session. Specifying the original external ID succeeded. A command-line override does not represent picker consent. |
| Original executable, no endpoint conflict | The same registry check allowed the original provider and refused a different one. |
| Original executable, conflicting endpoint | **Unsafe.** The alternative HTTPS receiver on 19006 received a message containing previous synthetic context. The gateway could not enforce the session record. |
| Retirement | The consent flow through the launcher preserved the original transcript prefix, made no automatic inference and completed a simulated native turn before removal. |

Removing a project conflict did not always restore the saved model. In `after_denials`, the CLI tried to restore a different route and could not send. Reopening the same ID with its original exact model worked. An explicit `--model` never authorizes a different provider on an already bound session. A `source=resume` post event can appear without a pre event. In other cases the CLI emitted only startup and prompt events. Missing events did not clear the binding.

We tested the internal slash command with an explicit session ID. We did not exercise every interactive search or fork option. The fixture checks the session ID on internal resume and prompt submission. It counts HTTP deliveries, including non-streaming requests, to establish the destination. The test case with a trusted alternative receiver deliberately separates endpoint selection from TLS trust. It does not show that an agent could install that certificate, create a conflicting file or retrieve a credential.

**Decision.** Continue testing the user launcher with mocks. Keep activation and publishing blocked. Neither PATH precedence nor the registry can force other callers through this gateway. The synthetic direct-launch control is a required reproduction of that failure. No machine-wide control was added. Contractual uncertainty remains [separate](../../mvp.md#provider-contracts).

### Evidence

- [main](./main.json) from guest `fc7fec7c-d4bb-46c6-b0e7-f5b5c67d8280`
- [launcher](./launcher.json) from guest `e42bc29a-9083-45d0-b90b-00f7a057d868`
- [retirement](./retirement.json) from guest `a5a4f406-b95a-44cf-a910-31cf07fafe47`
- [routing](./routing.json) from guest `7edd2dce-476a-4a9f-af63-560a371498f5`
