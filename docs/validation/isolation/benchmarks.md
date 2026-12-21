# Reproduction and incremental cost

[Decision](README.md) · [Raw samples](results.json) · [Supervisor](../../../experiments/isolation/suite.py)

The reference run is TermSquad job `f1081846-9a05-4bc7-a38d-c0429d891d4a` on Linux 6.1.192 amd64 with Claude Code 2.1.354, Go 1.22.2, Bubblewrap 0.9.0 and socat 1.8.0.0. The comparison uses the [same Go gateway](../../../experiments/local/gateway.go) from `bd13bc3` in the same guest and process before and after the managed profile. The controls are applied to the CLI and its tools. Comparing measurements from different hosts would confound their cost with host variation.

## Run only through TermSquad

From the repository on the coordination machine, send a clean filtered snapshot with no environment forwarding. Never invoke the script directly on a workstation.

```sh
termsquad sandbox quota
termsquad sandbox run --artifact export -- bash experiments/isolation/run.sh
```

The [runner](../../../experiments/isolation/run.sh) needs a disposable Ubuntu guest with sudo, apt metadata for the named package versions, npm, Python 3, OpenSSL, curl, iproute2 and util-linux. The kernel must allow mount, PID, user and network namespaces for the required operations. [Linux sandbox prerequisites](https://code.claude.com/docs/en/sandbox-setup) can vary with distribution and AppArmor policy. Do not disable existing host protections to make this work.

The script refuses a Git checkout, a preexisting Claude profile at the checked paths or a managed settings directory. The ephemeral guest receives the temporary CLI through npm, Go from distro archives, and Bubblewrap and socat plus their dependency from packages checked against guest apt metadata. It installs test utilities only in the disposable guest. Public downloads finish before any Claude process starts. A private lab uses fresh certificates and no external network routes. The supervisor uses the previous spike's fixture definitions up to their entry point and substitutes a dedicated identity directory, harmless Read marker and Bash completion marker. No production config is involved. Keep the fixture version pinned.

After the run require exit 0, explicit remote cleanup confirmation and a complete exported `results.json`. Inspect both `checks` and `gates`. The 13 observations include reproduction of failure cases. Both release gates were false. A successful experiment is consistent with a NO-GO. A timeout is not evidence of immediate refusal. The only exported files are the three isolation source files and aggregate results. Earlier preflight runs and interrupted attempts are excluded from the tables.

## CLI cost with a fresh process for every sample

One discarded warmup and nine serial samples per profile and workload. Both workloads use the saved CheaperInference fixture. The second includes a real Bash invocation that prints a constant and returns a tool result. Every warmup and timed Bash sample must contain the command completion marker in its tool result. The performance command is separate from the adversarial command. Medians use monotonic elapsed time and Linux wait4 accounting for the CLI invocation. CPU is user plus system time. Peak RSS is the reported high-water mark, not simultaneous memory summed over the process tree. Deltas are differences of medians.

| Metric | Original Go profile | Managed profile | Delta |
| --- | ---: | ---: | ---: |
| One turn wall, ms | 206.99 | 347.80 | +140.81 |
| One turn CPU, ms | 209.52 | 252.90 | +43.38 |
| One turn peak RSS, MiB | 137.73 | 149.81 | +12.08 |
| Bash turn wall, ms | 243.62 | 543.39 | +299.77 |
| Bash turn CPU, ms | 263.31 | 398.77 | +135.46 |
| Bash turn peak RSS, MiB | 141.48 | 158.44 | +16.96 |
| Four processes, one parallel batch wall, ms | 261.66 | 411.9 | +150.24 |

Both parallel batches delivered one native, two CheaperInference and one Command Code request, with expected IDs and authentication. The native PTY picker showed all five labels and saved an external choice. A subsequent launch delivered the saved selection to port 19002. These were scripted mock turns. There was no authenticated conversation or general compatibility test of MCP, plugins, networking, package installation or macOS.

## Gateway process and streaming

| Metric | Original Go profile | Managed profile |
| --- | ---: | ---: |
| Gateway CPU for nine one-turn samples, ms | 30 | 30 |
| Gateway CPU for nine Bash samples, ms | 60 | 50 |
| Gateway RSS after one-turn batch, MiB | 10.34 | 10.9 |
| Gateway RSS after Bash batch, MiB | 10.75 | 10.68 |
| First SSE body byte median / p95, ms | 1.252 / 1.817 | 1.261 / 1.984 |
| Full stream median / p95, ms | 61.671 / 63.058 | 61.617 / 62.238 |

Gateway CPU uses differences in procfs process ticks. Small changes can disappear at that resolution. Resident pages are snapshots and the gateway stays warm across profiles. Twelve timed HTTPS requests per profile followed a warmup on a persistent connection. The mock delayed completion by 60 ms. The transport probe uses a Python client to check early delivery through the gateway. It excludes the CLI sandbox, terminal rendering and real inference. The CLI separately consumed successful scripted SSE and tool results.

This is a fixed-order comparison in one disposable guest. It includes CLI startup on every turn, so it cannot predict recurring cost inside a warm interactive conversation. It does not isolate individual policy switches, total sandbox helper RSS, long-term idle overhead, enrollment time or network throughput. The profile increased observed CLI costs and imposed functional restrictions even though the Go server was unchanged.
