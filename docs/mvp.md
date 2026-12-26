# Linux MVP validation

**Private Linux x64 preview only.** The [archive validation](validation/package/README.md) covers installation and removal on a dedicated Linux account. The [manual validation](validation/readiness/README.md) covers a separate build used for Claude and CheaperInference. Neither establishes contractual authorization. Public distribution remains on hold.

## Historical baseline and default build

The [MVP acceptance review](validation/admission/README.md) records the launcher, independent profile and session checks before the private preview. The findings below describe the earlier experiments and the disabled default build. Only the explicit preview packaging step enables account-based installation.

The [independent profile evaluation](validation/profiles/README.md) separated ordinary stock launches from OpenCCModels history. It also exposed a provider change on new child IDs. The gateway now blocks those children before dispatch. The remaining sections describe the earlier shared-profile baseline.

The [endpoint precedence follow-up](validation/endpoint/README.md) tests both official settings flags, including model changes during resume. The later [launcher validation](validation/launcher/README.md) adds provider binding and evaluates the remaining direct-launch risk. The default installation remains blocked.

In the original experiment, a user setting points Claude Code at loopback port 19003. A controlled project setting points it at a different loopback receiver. Under Claude Code 2.1.354 the second receiver got the original CheaperInference ID. The gateway had no opportunity to reject it. This agrees with [settings precedence](https://code.claude.com/docs/en/settings#settings-precedence). The negative control uses a second listener with an accepted lab certificate so the test isolates endpoint precedence. It demonstrates a configuration conflict. It does not show that an agent created the file, stole an identity or broke TLS.

The earlier [managed profile](validation/isolation/security.md) could pin the destination. It needed a system policy. This MVP neither installs that policy nor escalates privileges. A check at setup cannot cover every future working directory. A missing hook or a previously untrusted project becoming trusted cannot be the final security control. A production release needs an enforceable user-level transport binding before credentials are attached, including resume and auxiliary requests.

Both the CLI and the Go executable reject normal activation. The QA runner enables an isolated test build, checks a synthetic home and a loopback-only network, and uses three fixed HTTP receivers inside that namespace. No product configuration accepts an arbitrary upstream URL. The normal build is deliberately unusable for live routing. Never enable the test build for a real profile.

## Architecture and trust

The installer runs in the user's account. It installs an official local plugin, updates user settings, creates separate client and control certificates and starts a single Go process. The gateway authenticates the leaf certificates separately and listens only on 127.0.0.1. The client cannot call management operations. The controller never returns key values. A file lock handles competing starts. The user systemd unit is optional. The lab disables service manager access and rejects inherited session bus and runtime directory settings. On hosts without a user manager, setup launches a detached gateway and a SessionStart hook checks availability on later starts. A stopped service may require a new session. There is no polling daemon.

The trusted computing base includes the Linux kernel, the unmodified harness, the installer, the local service, and trusted fixed-function integrations. The relevant adversary is a model acting through tools, including descendants of shell commands. The user is trusted to supply a clean profile. Unconfined arbitrary execution with the same UID can exercise the user's authority. mTLS alone cannot separate such processes. Arbitrary host-capable MCP servers, hooks and plugins, bypass modes, editable trust roots, compromised operating systems and malicious administrators are outside the verified profile. See [the prior reachability review](validation/reassessment/README.md).

The tool profile requests Bubblewrap isolation, denies unsandboxed retry, restricts filesystem access and supplies separate Read and Edit rules. This may limit package downloads and other network-dependent work. See the [sandbox limits](https://code.claude.com/docs/en/sandbox-admin-config). The security tests use fixed synthetic operations. They do not prove containment of all agent actions.

### Credentials

The setup terminal reads without echo. No slash command accepts a key. The gateway disables core dumps and process dumpability. A compatible Secret Service installation can be addressed through secret-tool. The [standard](https://specifications.freedesktop.org/secret-service/latest-single/) does not require per-application access controls. Checking the binary or D-Bus address does not prove separation. This path remains unverified. In particular, a real deployment must verify denied agent access to the session bus and the keyring before enabling it. An unavailable stored key cannot authorize a request.

The lab build enforces detached launch and refuses keyring operations so it cannot change host secrets. The exercised guest had no keyring and no swap. Memory-only setup refuses active swap. This is a startup check, not a guarantee of zeroization, hibernation safety or future swap policy. RAM keys disappear on restart. The session registry persists only opaque session IDs, external IDs, revisions and turn status. Provider state stores catalog information and connection flags. The service does not keep prompts, responses or OAuth tokens on disk.

### Provider contracts

| Provider | API and behavior |
| --- | --- |
| Native Claude | The test accepts a fixed synthetic marker. The real login remains outside this experiment. |
| [CheaperInference](https://api.cheaperinference.com/api-reference) | Messages, count tokens and text catalog. X-Api-Key. Internal infrastructure selection may vary for the chosen model. |
| [Command Code](https://commandcode.ai/docs/provider) | Provider API Messages and model list. Bearer authentication. CommandCode-Session-Id follows the incoming session. An eligible plan is required. Token counting is refused. |

Provider identities use `occ/ci/<id>` and `occ/cc/<id>`. The gateway constructs fresh outbound headers. It refuses unknown routes and redirects, bounds request size and streams successful responses with cancellation propagation. A catalog is refreshed on demand after 24 hours or explicitly by the user. The fixture normalizes capabilities to a tools flag and a supported endpoints list. Production catalog schemas, account scopes, model support, request parameters, pricing and real streaming behavior remain unverified. Neither catalog completeness nor a live connection is implied by a successful mock.

[Anthropic's gateway documentation](https://code.claude.com/docs/en/llm-gateway#subscriptions-and-gateways) describes subscription authentication through a configured endpoint and excludes third-party model routing from support. A subscription gateway would receive the native authorization header and need to pass it to Anthropic. [The authentication terms](https://code.claude.com/docs/en/legal-and-compliance) restrict developer intermediation of session credentials. The intended user-operated OSS deployment has no hosted OpenCCModels backend. Its contractual status requires clarification independently of the technical blocker. No OAuth forwarding is enabled.

### Session retirement

A picker event and the gateway's pre-dispatch record identify affected sessions. Uninstall freezes forwarding and reads local sessions through the official SDK. It requires per-session approval, an exact native target and a real user-authored next turn in the same conversation. It checks the gateway completion record and SDK history before removal. Interrupted, missing or unverifiable histories can keep removal pending. A branch, a missed selection or a concurrent writer can invalidate the inventory. The user-scope freeze controls only requests that reach the gateway. Exhaustive discovery, abrupt interruption recovery, retention changes and multi-profile teardown remain unproved. See [previous retirement evidence](validation/session-retirement/README.md).

## Portability

The npm entry point is shared across platforms. Platform selection is confined to the installer boundary. Linux-specific dependency checks, storage directories, keyring detection, sandbox settings and process launch live together. Go uses build constraints for process hardening, single-instance locking and OS secret access. Unsupported builds return before starting a listener. The TLS transport, credential separation, catalog handling, session state machine, picker and commands are shared.

Implementation order is Linux, macOS, WSL2, native Windows. WSL is detected from the kernel release and kept separate from native Linux because Windows interoperability and host access require tests of their own. Darwin and Windows builds were cross-compiled in Linux with CGO disabled. These checks cover compilation only. For each new target, implement the platform-specific operations, verify live tool isolation and restoration with the same mock cases, and keep the same setup command.

Reproduce the build checks in a disposable guest with Go 1.22 or later from the gateway directory.

```sh
go test -race ./...
go vet ./...
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -o /tmp/occ-linux .
CGO_ENABLED=0 GOOS=darwin GOARCH=arm64 go build -o /tmp/occ-mac .
CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -o /tmp/occ.exe .
```

## Results from the final package

The [main run](validation/mvp/linux.json) and [retirement run](validation/mvp/retirement.json) used the same sources. The client was Claude Code 2.1.354. The fixture ran as an unprivileged user without a system policy. The guest bootstrap alone used elevated permissions to prepare the network namespace, dependencies and synthetic identities. The runner installed dependencies from the lock file and exercised a local npm tarball through offline npx. There was no registry publication.

| Exercise | Observation |
| --- | --- |
| Setup and second setup | Two external rows and the status line were installed. Settings were unchanged after the second setup. |
| Local commands | The provider listing, status off/on and native picker produced zero observed mock inference requests. |
| Same conversation | Four completed turns carried their distinct markers to ports 19000, 19001, 19002 and 19000 respectively. Every turn retained the initial marker. |
| Tools | A real Bash tool completed and its result returned. Its probe could not read the client identity, connect to the gateway or rewrite user settings. Read returned an ordinary marker and did not return the protected marker. |
| Credential boundary | The client certificate could not use the management API. The synthetic keys were absent from the guest profile scan. A redirect was rejected without following its location. |
| Project conflict | **Failed.** An existing per-project destination received a raw external ID on 19005. The release gate is false. |
| Restart | Invoking the startup handler produced a new gateway PID. Both RAM keys were absent. An external call returned 403 with zero deliveries. |
| Removal | A clean profile was restored with no extra settings keys. Deferral retained the endpoint and freeze. A separately approved synthetic migration had zero pre-message requests, a native turn and the original transcript bytes as a prefix after removal. |
| Coverage limits | No live provider, host keyring, systemd user manager, reboot, macOS, WSL2 or native Windows runtime was exercised. The historical MCP and subagent findings are scoped to their original fixtures. |

The QA runner asserts the twelve functional checks separately from the routing gate. A successful lab exit does not authorize deployment. The receiver records only classifications. The `markers` field checks the current test marker anywhere in the request, while `prompt` checks only the last message. Auxiliary requests can produce multiple observations in one turn. No assertion treats their count as a billable request count.

### Performance

The main run sampled a warmed process after interactive use. Four workers made 100 measured native mock requests each per path over reused connections. Direct and gateway paths used the same scripted receiver implementation. Values are from a single guest run, with no live model latency.

| Measurement | Result |
| --- | ---: |
| Warm idle RSS | 12.41 MiB |
| Idle CPU in two seconds, OS tick resolution | 0 ms |
| RSS after concurrent load | 13.31 MiB |
| Gateway CPU at synthetic saturation | 45.94% of one core |
| Startup handler through readiness, including Node CLI | 155.6 ms |
| Median first byte, direct / gateway | 3.140 / 2.501 ms |
| p95 first byte, direct / gateway | 5.155 / 4.030 ms |
| Paced SSE first byte / completion | 4.13 / 64.33 ms |

The direct path used TLS to the mock. The gateway terminated TLS and reused HTTP connections to the private receivers. Timing noise and the different upstream transports prevent a claim of acceleration or a production latency bound. The warmed memory measurement exceeds the earlier approximately 5 MiB cold idle reference. Cold startup and warm residency are different measurements.

### Reproduction identifiers

- Main Linux run `538dfe5e-f972-43ca-a451-e4d098f768cc`
- Retirement run `ecd455af-f268-4a12-864f-cac251042c66`
- Cross-build and race checks `92bffeb4-8f71-45f2-88ee-070584099868`

See [the development ledger](superpowers/plans/linux-mvp.md) and [runner](../qa/run.sh). The preserved experiments use their own historical prerequisites. The current runner reuses their fixed lab helpers and does not change those sources.
