# Gateway benchmarks and reproduction

[Raw run](results.json) · [Runner](../../../experiments/local/run.sh) · [Workloads](../../../experiments/local/measure.py) · [Decision](README.md)

Recorded in TermSquad remote sandbox `8a9c8c0e-d3e3-4cdb-81f2-72643f448aaf`. Linux amd64, Claude Code 2.1.354, Node v22.24.0 running TypeScript directly, Go 1.22.2 with CGO off. The tables report the first run in fixed order, direct then Go then Node. All inference traffic used synthetic fixtures. A second full run in sandbox `a9789e93-543b-49fc-aceb-ab5ff06e1041` recorded the receiving port and whether the raw external ID arrived. Its measurements are available separately to show run-to-run variation. The Go version is the available lab toolchain, with no production version recommendation.

## Reproduce only on a fresh remote snapshot

From the repository on the coordination machine, use TermSquad's remote runner. Never run the script directly on a workstation. Include no extra environment, home mounts, credentials or other files.

```sh
termsquad sandbox quota
termsquad sandbox run --artifact export -- bash experiments/local/run.sh
```

The snapshot must have no Git directory or existing Claude profile. It needs npm, Node compatible with the .mts source, Ubuntu archive metadata for Go 1.22, Python 3, OpenSSL, curl, iproute2, util-linux and sandbox permission to create a network namespace and drop privileges. Check that the copied files include the hidden plugin manifest. The runner temporarily installs the pinned CLI under a private prefix and checks Go package hashes against the sandbox apt metadata. These public downloads precede isolation. It builds with standard libraries, sets up disposable TLS certificates and starts the test suite with only loopback available. No host trust store or global CLI installation is needed.

Require a successful job exit, inspect the exported results and confirm remote cleanup. The runner removes its temporary tree on exit. Only source and aggregate data should be exported. A partial JSON file after an interrupted run is inconclusive. Expect all 16 protocol flags per engine, all five picker labels, a saved external choice and a successful narrow rollback. **Expect a NO-GO decision** when the independent client or configuration controls demonstrate the failures described in [security.md](security.md). Check the independent request count separately. The archived first run at `b32753b` flagged client-key readability or any dispatch after the settings change. The [replication](replication.json) uses the updated runner. It checks independent client use, key readability and delivery to an unexpected port. A blocked request or a preserved route to port 19001 alone does not count as misrouting. Neither verdict certifies safety.

## Actual Claude Code process

Each variant ran the same headless CLI against the same mock implementation with the same model, message and client mTLS. The baseline went straight to the TLS fixture. The other paths inserted a TLS gateway and an additional HTTP loopback hop. After one discarded CLI warmup, nine new processes ran serially. A separate batch started four concurrent CLI processes. CLI wall time includes process launch, model turn and exit. CPU and maximum resident memory come from Linux wait4, excluding the separately running gateway.

| Metric | Direct | Go | Node |
| --- | ---: | ---: | ---: |
| Median CLI wall, ms | 164.03 | 175.98 | 168.34 |
| Difference of medians, ms | — | +11.95 | +4.31 |
| Median CLI CPU, ms | 166.40 | 173.84 | 169.65 |
| Median CLI peak RSS, MiB | 138.65 | 138.43 | 138.75 |
| Four CLI processes, batch wall, ms | 216.83 | 173.03 | 172.74 |

The concurrent batch is a functional observation. Its lower times through a gateway are insufficient evidence of an acceleration. Process startup and host scheduling can dominate these small differences.

## Gateway process alone

| Metric | Go | Node |
| --- | ---: | ---: |
| Median launch to TLS handshake, ms | 6.52 | 105.185 |
| Idle RSS, MiB | 5.23 | 69.35 |
| Idle CPU observed over 5 s, ms | 0 | 0 |
| CPU under load, one client, % of one core | 43.51 | 64.65 |
| CPU under load, eight clients, % of one core | 50.69 | 68.98 |
| RSS after one client, MiB | 8.06 | 78.64 |
| RSS after eight clients, MiB | 11.25 | 84.67 |

Startup includes the privilege drop and a readiness probe retrying after 2 ms on refusal, four launches each. Linux procfs reports resident pages at sample time and user plus system CPU with 10 ms ticks. No observed idle ticks in five seconds is a measurement bound. Post-load memory is a snapshot, not a peak. Load CPU divides process CPU time by elapsed batch time, including warmup, with no client think time. These percentages do not predict ordinary interactive use.

## Streaming transport

Python HTTPS clients isolate transport cost from CLI launch. Each persistent connection ran one warmup, then 100 timed Messages requests. Eight clients used a barrier and produced 800 samples. Each cell reports median / nearest-rank p95 in milliseconds from request initiation through the first SSE body byte or end of body. No model generated tokens.

| Load | Direct | Go | Node |
| --- | ---: | ---: | ---: |
| 1 client, first byte | 0.675 / 0.802 | 1.613 / 1.818 | 1.306 / 1.470 |
| 1 client, end | 0.893 / 0.987 | 1.790 / 2.192 | 1.427 / 1.703 |
| 8 clients, first byte | 5.572 / 10.169 | 7.530 / 14.201 | 5.889 / 10.169 |
| 8 clients, end | 11.076 / 17.747 | 15.105 / 26.398 | 9.866 / 17.106 |

One warm client added 0.938 ms with Go and 0.631 ms with Node at the median first byte. The server observed one distinct peer port for the serial batch and eight for the concurrent batch in each variant, consistent with connection reuse.

In a separate ten-request test the mock paused 60 ms before the final events. Median first byte and completion were 1.011 and 61.563 ms direct, 1.855 and 62.208 ms through Go, and 1.919 and 62.550 ms through Node. The first request includes the initial handshake. The early bytes arrived well before completion. The test does not measure rendered UI latency, token rate, long-stream memory or slow remote connections.

**Choice if reopened.** Go had substantially lower startup and resident memory on this host. Node avoids per-platform native binaries and had lower median transport latency here. No Rust variant was needed to resolve the security decision. Repeat on supported toolchains and macOS with longer trials, randomized order and realistic streaming before setting budgets. Neither runtime protects a client identity available to the agent.
