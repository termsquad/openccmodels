# Spike 3 — Can a local gateway protect an ordinary Claude Code session?

**NO-GO for the requested product.** A loopback service can route the lab traffic cheaply. It can keep provider keys outside the tool account. Two independent processes with that account's permissions still demonstrated enough authority to use the gateway or change where Claude Code sent a saved selection. Subscription traffic would also require handling Claude credentials. Do not start the MVP, sign in, send paid requests or distribute this experiment.

[Security evidence](security.md) · [Measurements and reproduction](benchmarks.md) · [First run](results.json) · [Replication](replication.json) · [Lab source](../../../experiments/local/)

## What changed since the previous decisions

- [Spike 1](../feasibility-decision.md) at `87b1e2d` remains NO-GO. A missing or failing mod could leave the original transport active. Here the configured transport itself terminates at the gateway. Routes work without loading the command mod. Losing a UI hook alone cannot trigger the old failure in this design.
- [Spike 2](../nexus/README.md) at `80de338` remains NO-GO. Nexus establishes how to combine picker rows and a common destination. Moving that destination onto the user's machine changes who controls the server. It retains the common authentication boundary. A working integration by another vendor establishes no permission for this project.

## Smallest architecture tested

```text
Claude Code (agent account)
  /model + settings               /providers and /status-line (local stubs)
       |
       | HTTPS + client certificate, 127.0.0.1:19003
       v
One gateway process (separate service account)
  exact model lookup -> fixed origin + fresh headers -> streamed response
    claude-sonnet-4-6   -> :19000   original mock-native marker
    occ/ci/shared       -> :19001   shared + CheaperInference marker
    occ/cc/shared       -> :19002   shared + Command Code marker + lab session ID
```

All upstreams are HTTP loopback fixtures inside a network namespace with no external route. Port 19004 is the direct mTLS comparison server. No OpenCCModels backend, database, Docker, periodic polling, local inference or conversation store is involved. The supervisor, mock servers and test clients are measurement equipment. Only one gateway runs at a time.

The [picker setting](https://code.claude.com/docs/en/settings-reference#modelpicker) adds labels without replacing Claude's UI. [Gateway configuration](https://code.claude.com/docs/en/llm-gateway) sets one base URL. [Network configuration](https://code.claude.com/docs/en/network-config) supplies the trust and client certificate paths. The gateway accepts uncompressed JSON up to 1 MiB for POST `/v1/messages`, buffers that request to resolve the exact ID, rebuilds headers and streams successful SSE bodies with connection reuse. Unknown routes stop before dispatch. The mock native path accepts a fixed fake API key only. Neither implementation supports OAuth. Both discard inbound auth on external routes.

The lab models two providers sharing an upstream ID. The Command Code header has a fixed fixture value. Real per-conversation affinity, plan eligibility, provider TLS, dynamic discovery, parameters, token counting, pricing and accounting remain unverified. Serving infrastructure behind a pinned CheaperInference API and model would be that provider's responsibility. The gateway must never switch API or model on failure.

## Three different decisions

| Question | Finding as reviewed on 2026-12-21 |
| --- | --- |
| Can the transport work? | Yes for controlled Messages fixtures on Linux with Claude Code 2.1.354. The picker, three routes and local command registration worked. No subscription or paid provider was used. |
| Is the mixed use officially supported? | Anthropic documents the [gateway mechanism](https://code.claude.com/docs/en/llm-gateway) and expressly excludes using gateways to route Claude Code to non-Claude models from support. |
| Is this subscription design authorized? | No sufficient basis to proceed. [Developer authentication rules](https://code.claude.com/docs/en/legal-and-compliance) prohibit third-party intermediation of Claude.ai credentials or session tokens and routing through users' subscription credentials on their behalf. The proposed local design would have to handle those credentials. |

With a saved subscription active, changing just the base URL sends the active authorization to the gateway. Passing on native requests requires forwarding the authorization and OAuth capability. An overriding gateway credential or key helper changes the active credential and billing. Keeping a login on disk does not preserve subscription billing in that case. See [Subscriptions and gateways](https://code.claude.com/docs/en/llm-gateway#subscriptions-and-gateways) and [request headers](https://code.claude.com/docs/en/llm-gateway-protocol#request-headers).

Even transient processing by a locally installed, third-party gateway presents the intermediation issue. Dropping the header after parsing, avoiding storage or trusting the local operator cannot keep the credential out of that process. An opaque encrypted tunnel to one origin cannot read the model in the request body to select an upstream. No documented, enforced per-entry split before authentication was identified.

The applicable agreement depends on account, region and deployment. The [Consumer Terms](https://www.anthropic.com/legal/consumer-terms) address competitive uses and automated access with exceptions. The [Commercial Terms](https://www.anthropic.com/legal/commercial-terms) include use restrictions in D.4. Lack of support alone does not establish a contractual prohibition. This is a conservative engineering release decision, not a legal opinion. Obtain written clarification from Anthropic covering this specific open-source, user-operated mixed gateway and applicable agreements, plus provider review and explicit user approval before any live test. Authorization alone would leave the security failures unresolved.

## What would justify another spike

1. A documented, enforced Claude Code route that keeps subscription authentication exclusively on the direct native path and denies unknown or stale external IDs even when extensions or the gateway disappear. Alternatively, a separately approved product scope could remove subscriptions and use API billing. This would still need support and security review.
2. OS or client enforcement that prevents agent-controlled code from using the client identity independently, modifying routing, or controlling the trusted caller. Demonstrate denial of both successful negative controls in [security.md](security.md) without a wrapper or reliance on a mod.
3. An approved install, enrollment and recovery mechanism for both platforms. Repeat adversarial tests across restarts, config precedence, upgrades, cancellation and resumption before considering live use.

If those conditions change, the smallest candidate is a TypeScript npm installer with verified platform-specific Go binaries and a single OS-managed local service. Go's smaller measured footprint justifies evaluating that packaging cost. No installer, background service registration, authenticated integration or publishable package was built.
