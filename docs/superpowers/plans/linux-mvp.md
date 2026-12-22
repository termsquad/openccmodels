# OpenCCModels MVP implementation ledger

**Goal** — Prove the existing Claude Code workflow with a packaged local extension and synthetic providers, retaining the earlier safety results.

**Base** — TermSquad main at `a872318`, with feasibility history through `7ee512d`. The two roots were joined without rewriting earlier commits. All six historical branch tips were restored and pushed.

| Work item | Verification |
| --- | --- |
| Routing and credentials | Start with missing gateway tests, then exercise model mapping, isolated headers, redirects and cache expiry. Run Go tests, race checks and vet. |
| Installer and UI | Start with a missing TypeScript module. Compile and test configuration ownership, status output, command grammar, duplicate IDs and OS detection. Pack the CLI and install a local marketplace plugin. |
| Session safety | Confirm a native reply and a newly appended user turn through the SDK. Keep the authorization separate from completed history verification. Block incomplete removal. |
| Linux exercise | Run the official CLI in a PTY using the same installed package as the command tests. Verify the four-turn route and the project override control independently. |
| Portability | Keep the CLI invocation shared. Isolate OS settings and process handling. Compile the Go component for Linux, macOS and Windows. Defer runtime claims for other platforms. |

**Ruling** — Block activation outside the test guest because project settings can override the endpoint. This leaves real-world installation unavailable. No privileged fallback is permitted.

**Ruling** — Disable the user manager and system keyring inside the lab build. Network namespaces alone do not isolate host session sockets. The detached launch and RAM profile are exercised. Host service and vault integrations need their own isolated validation.

**Review** — A fresh read-only review identified premature retirement acceptance, overlapping consent grants, cleanup ordering, access to host session services, failed catalog retry frequency and missing negative-control coverage. Updates reserve the migration grant before dispatch, require an SDK-confirmed turn before purge, track plugin cleanup, prevent the lab build from using the host keyring, throttle failed catalog refreshes and tighten the test probes.

Use the [MVP report](../../mvp.md) for the observed results and unresolved limits. No package or release is approved.
