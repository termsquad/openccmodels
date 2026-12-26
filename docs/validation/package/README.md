# Private npm archive validation

The Linux x64 preview is an unpublished npm archive. Both manifests set `private: true`. The [installer instructions](../../../README.md#install-the-preview) require a clean, unprivileged test account. The npm registry does not supply this preview.

## What changed

`npm run pack:linux` builds TypeScript and a static Go gateway in a fresh temporary directory. It copies the local plugin, README and MIT license, removes development dependencies and package scripts, then runs npm pack. A stale local build cannot supply the gateway. The source checkout's ordinary build still refuses activation.

For the preview, both executables use the current OS account's home. A shell variable cannot select a different home. The CLI checks the platform, terminal, original Claude Code version, namespace support and launcher locations. It refuses incompatible setups, including an occupied `~/.local/bin/claude`. There is no system service or keyring in this profile. A gateway restart requires entering the CheaperInference key again with `occ`.

The trusted environment includes the terminal, account, PATH, original executable, Node installation, npm cache and installation directory. Use a dedicated test account and keep installer files outside agent workspaces. Avoid untrusted plugins, hooks, MCP servers and bypass modes. This preview does not isolate arbitrary processes running under the same UID. Do not disable existing workstation protections to satisfy the preview requirements.

## Reproduce in a disposable guest

Run each command with the repository as the snapshot root. No login or API key is needed.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh package
termsquad sandbox run --artifact export -- bash qa/run.sh main
termsquad sandbox run --artifact export -- bash qa/run.sh pair
termsquad sandbox run --artifact export -- bash qa/run.sh private-check
```

The package job downloads the pinned Claude Code distribution and prepares dependencies before isolating the network. The test harness mounts an empty temporary account home and drops privileges. Only loopback is available during the interactive CLI checks. Go is absent from the consumer PATH. The package and checksum are returned in `export/`. Verify them with `sha256sum -c SHA256SUMS` in that directory.

The first path installs the local archive with `npm install --omit=optional --ignore-scripts`. It then exercises `npx openccmodels setup` twice, `claude`, `occ` and `npx openccmodels uninstall`. The second path uses `npx --yes --package=/absolute/path/to/archive.tgz openccmodels` with the same npm options and a populated cache in an empty working directory. Both paths use the actual packaged executables. They verify signed-out setup and removal. The separate mock suites test inference routing with loopback receivers.

## Evidence

The initial red run `34404d4e-362f-4181-be0c-f4be840d06ff` lacked a packaging command. Run `3e21bc95-c8c5-44cc-879f-e43df3399932` passed both installation paths before the final README update. The main regression run `d3c6916f-0a22-4459-a7fd-d54b5f8393d4` passed all 13 checks and the routing check, including project override, tool isolation, concurrent requests, restart and pending removal.

Package run `4f6271b4-c938-40da-8c9a-cb726a6e841a` used Node 22.24.0, npm 10.9.9, Go 1.22.2 and Claude Code 2.1.354. The package job passed 12 Node tests, the Go tests and Go vet. The two interactive installation paths passed. Setup rejected a non-interactive invocation. The launcher rejected an inherited synthetic Anthropic key and an alternate HOME. Both uninstall paths preserved the default profile's settings. The installed archive was signed out throughout.

| Private artifact | Observed value |
| --- | --- |
| File | `openccmodels-0.1.0-experimental.0.tgz` |
| SHA-256 | `38579b1705c42e726a54aaf29c2503f2fa8b1b2426201cd47639d23aa453eaae` |
| Archive | 2,659,151 bytes, 18 files |
| Unpacked package | 6.1 MB reported by npm |
| Consumer node_modules | 80 MiB on disk including production dependencies with optional packages omitted |

This digest identifies the tested file. Rebuilds can differ by toolchain. The archive excludes the npm cache, Claude Code, account data and QA fixtures. No package or release was published.

The separate pair run `43bd2672-cfdb-4b42-9f30-6870533059c1` passed five mock turns through the native picker, from Claude through three distinct CheaperInference IDs and back to Claude. The fixture checked the destinations, prior context and synthetic authorization on each turn. The provider menu and status toggle triggered zero inference requests. The signed-out guest-bound run `0183efa8-2b93-46eb-a57e-8fc367d2b633` preserved an existing profile preference, verified the subscription login option and restored settings on removal.

Live provider billing, subscription eligibility and authenticated inference with this archive remain unverified. The [earlier manual session](../readiness/README.md) used a different, guest-bound build. Command Code remains mock-only.
