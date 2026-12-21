# Phase 0 — TermSquad isolation

The coordinator used a Git branch and filtered TermSquad Remote Sandbox snapshots. No local Claude process, login, build or test was started. No HOME, environment variable, session or credential was forwarded. The initial snapshot contained only LICENSE. The first job verified a clean remote home without Claude state, absence of inherited provider variables, and recovery of a requested file through the artifact channel.

| Probe | Result |
| --- | --- |
| Linux x86_64, Node 22.24.0, Python 3, npm | Available |
| Remote job standard input | No terminal |
| Local PTY inside remote job | Available for scripted synthetic input only |
| Private human terminal or attach channel | BLOCKED |
| Official installer host and downloads host | DNS resolution failed in the probe |
| npm registry | HTTP 200 |
| Official npm package in a temporary prefix | Claude Code 2.1.353 verified |
| Separate network namespace | Only loopback was available for Claude and mocks |
| Stock interactive startup offline | Could not reach the first-run connectivity check |

The installed TermSquad CLI offers quota, list, stop and run. It streams output and error from a background command. Neither the CLI nor the available integration documents a private human input channel into that process. An automated pseudo-terminal does not resolve this. A future live test requires a supported private interactive channel, verified with dummy data, and the user's direct participation. Never forward a key, paste a login code into chat or log the authorization URL.

The official [npm installation](https://code.claude.com/docs/en/setup) was used only inside disposable jobs. The test environment is deliberately offline after installation. No subscription behavior or live provider connectivity can be inferred from these tests.

## Cleanup and coordinator verification

TermSquad reported confirmed cleanup after each disposable job, including the failing acceptance runs. The final job returned the eight reviewed source and test files plus results.json. Only these files were recovered from the job. The working CLI installation, temporary projects, mock homes and generated types were disposable. The quota changed from 287 to 274 minutes remaining. Remote execution kept installation, test CPU, memory, working disk and process time off the coordinating VM.

The main VM's Claude symlink already pointed to 2.1.354 at execution start, distinct from the earlier planning observation of 2.1.353. The target stayed 2.1.354 and the size, permissions, inode and modification time of settings.json remained stable during execution. The symlink inode and timestamps, plugin directory timestamp and .claude.json metadata changed between checks. No process attribution is established. We did not execute the main CLI or write its files. The checks cannot certify that all local state stayed byte-for-byte identical.
