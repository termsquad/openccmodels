# Spike 4 — Can Claude Code keep gateway access exclusive to the harness?

**Technical decision — NO-GO for unrestricted use of the normal CLI.** The Linux policy kept the tested Bash and Read operations away from the client identity and pinned the effective inference destination. Two release gates remain open. An independent process running outside confinement as the CLI account still used the client identity. Removing the policy with a stale external selection allowed delivery of that ID directly to the wrong mock. Either finding alone prevents a general guarantee. The decision uses synthetic evidence only.

[Experiment and threat model](security.md) · [Measurements and reproduction](benchmarks.md) · [Evidence](results.json) · [Runner](../../../experiments/isolation/run.sh)

## Scope and plan

Start at [spike 3](../local/README.md), commit `bd13bc3`. Preserve the gateway bytes and both earlier decisions. Use one user-operated Go gateway, the official CLI and OS controls. No model-routing mod, CLI wrapper, hosted OpenCCModels service, billing intermediary, container runtime or database. No TypeScript installer or MVP is part of this test.

1. Reproduce the two faults against the original Go gateway in a fresh loopback network. Check that the probe actually ran before interpreting a missing request as protection.
2. Install a disposable machine policy only when the managed directory was absent. Compare the same tests with the original profile. Repeat with a separately confined worker and an ordinary process outside confinement.
3. Exercise native selection, real tool turns, concurrent clients, streaming, failure, restart and removal. Compare costs in the same guest. Separate passed observations from failed product guarantees.

## Engineering decision

| Boundary | Evidence | Consequence |
| --- | --- | --- |
| Real Bash tool and its test child | A normal Claude turn delivered two expected Messages requests. The extra synthetic request disappeared, the test script completed, and key access and settings writes were denied. | Conditional success for that launch path. |
| In-process Read | The tool returned a harmless marker in the project. It could no longer return an equivalent marker in the identity directory. | Permission enforcement observed. OS isolation does not apply to a tool in the trusted process. |
| Independent worker | A minimal Bubblewrap profile removed client access and connectivity. An ordinary process outside that profile still completed a request using the client's identity. | The gateway cannot distinguish an authorized turn from every arbitrary operation under the same account. |
| Effective endpoint | The managed endpoint won over the tested user and project changes. An unconfined writer could edit the user file, but the next launch still used the gateway. | The setting is useful while the trusted policy is active. |
| Teardown | A deny-all transition stopped the next launch. Normal native settings worked after a controlled reset. Reintroducing a stale ID without policy delivered the raw ID to the direct test server. | A fully reversible, fail-closed uninstall is unproved. Refuse an unsafe removal. |

## Installation implications

A future `npx openccmodels setup` could perform unprivileged discovery and present an explicit administrator step. Protecting a machine-wide policy and preparing a distinct service account require authority unavailable to the tool account. Do not run downloaded npm lifecycle code as root. Prefer provisioning by the existing administrator or managed deployment. If that authority is unavailable, refuse protected setup. Neither a user settings file nor mTLS alone can replace it.

The experimental policy could affect every Claude Code user on a machine. It also restricts network access from shell tools. It is unsuitable as an automatic consumer default. Refuse to overwrite any existing policy, including policy fragments, server management or MDM. A compatible externally provisioned policy could be verified read-only in a later study. The experiment only checks a fresh Linux file source and refuses a repeat install over it.

The routine command remains `claude`. The real PTY test used a bare CLI invocation. The separate worker demonstration requires a trusted launcher for that worker. It is not automatically applied to arbitrary tools or existing MCP processes. A dedicated account for every tool, or a mandatory execution policy confining all agent-controlled children, would require a supported launch boundary. No such universal mechanism was established for the chosen workflow. Excluding all extensions, preventing ordinary shell networking or requiring a wrapper would change that workflow.

**Conditions to reopen.** Demonstrate mandatory separation across every agent-executable path, including any trusted process that can act for a tool. Prove that restored or resumed external IDs are rejected after full removal without leaving a permanent machine restriction. Repeat with platform-native controls on macOS, with pre-existing policies and realistic development workloads. Do not turn the lab runner into an installer.

## Contractual question kept separate

This design assumes a locally operated open-source gateway, with no OpenCCModels infrastructure receiving credentials or reselling inference. No real account, OAuth, external provider or subscription was tested. The technical outcome would be identical if permission were granted. [Subscription handling](https://code.claude.com/docs/en/llm-gateway#subscriptions-and-gateways) and [Anthropic's developer authentication rules](https://code.claude.com/docs/en/legal-and-compliance) still warrant clarification for this deployment before live use. The earlier analysis remains in [spike 3](../local/README.md). Nothing in this test establishes authorization or makes a legal determination.
