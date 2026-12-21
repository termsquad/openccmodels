# Spike 2 — Can Nexus routing preserve a direct Claude subscription?

**NO-GO under the current requirements.** Nexus demonstrates a shared picker backed by a shared inference gateway. The tested Claude Code interfaces do not bind each picker entry to its own destination and credential. The [first spike](../feasibility-decision.md) remains unchanged at commit `87b1e2d` on `technical-feasibility-spike`.

## What the public implementation does

Reviewed Fireworks Nexus CLI 0.12.11, [revision 06f363b3a8a2](https://github.com/fw-ai-external/nexus-cli/tree/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53). This concerns the terminal CLI, not the separate Desktop integration.

1. **Picker.** [Activation](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/lib/harnesses/claude/index.mjs#L905-L950) loads the registerable catalog and normalizes IDs. [Picker construction](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/lib/harnesses/claude/settings-model-picker.mjs#L62-L89) builds labeled, deduplicated options. [Settings assembly](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/lib/harnesses/claude/core.mjs#L1152-L1194) merges them into user-level `modelPicker.options`. With no explicit tier pins, Claude's tier aliases remain. A new default can still be Nexus Auto. An entry labeled Claude says nothing about its HTTP destination.
2. **Destination.** [Provider environment](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/lib/harnesses/claude/core.mjs#L932-L1036) sets one `ANTHROPIC_BASE_URL`, normally [https://api.fireworks.ai/inference](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/lib/fireworks/model-id.mjs#L24). Claude Code sends the selected model ID to that base. For [Nexus Auto](https://docs.fireworks.ai/nexus/auto), Fireworks chooses a serving model per turn. Its private server-side implementation was not examined. This integration does not need a mod to decide the destination for each request.
3. **Sign-in.** [Nexus setup](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/lib/harnesses/claude/index.mjs) leaves Claude Code in charge of attaching its active authentication. By default Nexus adds `X-Fireworks-Api-Key` through `ANTHROPIC_CUSTOM_HEADERS`. The [upstream authentication tests](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/test/harnesses/claude/claude-auth-matrix.test.mjs) exercise synthetic subscription files, retained native tier slots and restoration. Preserving a file is distinct from where its active credential travels.
4. **Credential precedence.** The [Fireworks setup guide](https://docs.fireworks.ai/nexus/harnesses/claude-code) explains why the optional [key helper](https://github.com/fw-ai-external/nexus-cli/blob/06f363b3a8a2c6b697b38e352d9834a7a2d8ee53/packages/setup-cli/lib/harnesses/claude/key-helper.mjs) normally defers to the custom header for a signed-in subscriber. Forcing the helper puts API-key authentication ahead of the subscription. The documented manual token-based setup also changes the active credential.

[Anthropic's gateway guidance](https://code.claude.com/docs/en/llm-gateway#subscriptions-and-gateways) resolves the key distinction. If a claude.ai login stays active, inference still goes through the configured gateway. The [gateway protocol](https://code.claude.com/docs/en/llm-gateway-protocol#request-headers) states that the login token travels in Authorization and the upstream requires the OAuth capability in anthropic-beta. Supplying a replacement gateway credential instead changes whose usage is billed. Neither case preserves a direct, subscription-authenticated native path alongside an independent external path.

This is a conclusion about the documented client contract. We did not observe a real OAuth request, inspect private gateway infrastructure or establish what Fireworks stores. Anthropic also [does not support routing to non-Claude models through third-party gateways](https://code.claude.com/docs/en/llm-gateway). This support statement is separate from the technical decision.

## Offline evidence

The [runner](../../../experiments/nexus/run.sh) fetches the pinned public sources and the official CLI package into a clean TermSquad Remote Sandbox. After dependency retrieval it puts the upstream tests, configuration builders, Claude Code 2.1.354 and all three sinks inside a fresh loopback-only network namespace. The sinks terminate requests locally. No real tokens, logins, API calls to inference providers or forwarding were involved.

- [Upstream results](upstream.txt) cover five test files on authentication, picker merge and precedence, native slots and helper behavior. Of 170 tests, 169 passed and one was skipped.
- [Settings fixture](../../../experiments/nexus/settings.mjs) calls the real Nexus builders with one synthetic catalog choice. It checks the original base and extracts just the generated picker and custom headers. The harness replaces destinations with loopback and supplies synthetic client authentication. The bearer case uses a dummy environment bearer, never a subscription token.
- [Probe](../../../experiments/nexus/probe.py) observes the real picker through a scripted PTY. Both native and external rows appeared. Selecting the external option saved `glm-latest[1m]`. Separate headless invocations measured HTTP behavior. This does not demonstrate a live round trip in one subscription conversation.
- [Observed requests](results.json) include one successful synthetic SSE turn per case. The runner's exit 0 means the shared transport was reproduced. It is not a pass for OpenCCModels security.

| Configuration | Requested model | Observed destination and marker classes |
| --- | --- | --- |
| Nexus headers and synthetic native API key | Sonnet or GLM | Gateway received both key markers for either ID |
| Nexus headers and synthetic bearer | Sonnet or GLM | Gateway received both bearer and Fireworks marker for either ID |
| Nexus headers with separate provider prefixes | CheaperInference/shared and Command Code/shared | Same gateway received both IDs verbatim, both key markers |
| Picker only, native base | GLM | Native sink received GLM and the native marker |
| Only Sonnet allowed, native base | GLM | Native sink received claude-opus-5-6 instead. No claim about UI warnings |
| Only Sonnet allowed, native base | Sonnet | Native sink received Sonnet |
| Independent provider profile | GLM or Sonnet | Both requests reached the external sink with only its synthetic key |

The GLM request body used `glm-latest` without the picker context suffix. No conclusion about production provider support follows from the synthetic names. The allowlist observation is specific to the tested user settings and CLI invocation. It does not characterize an organization's managed policy.

## Alternatives examined

| Approach | Decision |
| --- | --- |
| Native rows, model aliases, overrides or catalog discovery | [Picker fields](https://code.claude.com/docs/en/settings-reference#modelpicker) describe labels, model IDs and capabilities. [Overrides](https://code.claude.com/docs/en/model-config) translate model names. Neither binds a credential or origin to a row. |
| A common remote or local gateway | It must receive native authorization to forward subscription turns, or replace it. A local proxy is still an intermediary. |
| A protective switch hook plus a routing mod | [PreModelSwitch](https://code.claude.com/docs/en/hooks#premodelswitch) omits automatic and resumed changes. A missing mod also removes the route. [Event failure behavior](https://code.claude.com/docs/en/plugins/mods/events#handle-a-hook-that-fails) and the original mock counterexamples rule out relying on this combination. |
| Native-only allowlist plus a transport hook | Filtering access cannot establish a second transport. A substituted native model would still violate the no-fallback requirement. |
| Separate isolated processes or profiles | Can isolate credentials between sessions. A native ID in an external profile still goes to that profile's destination. This loses the single conversation and unified native picker. It is a different product. |

**Recommendation.** Keep the subscription client unmodified. Reopen this approach only with an official engine-owned provider binding that chooses the origin before authentication and refuses to dispatch an unresolved provider, including saved selections, unavailable integrations, reload, resume, subagents and ancillary requests. A viable design would use fixed independent endpoints for [CheaperInference](https://api.cheaperinference.com/docs/integrations/setup/claude-code) and [Command Code](https://commandcode.ai/docs/provider), with only each provider's credentials and the required per-conversation Command Code identifier. No exposed interface reviewed supplies that binding. No MVP or authenticated validation was started.

## Reproduction

Review the snapshot and run only through TermSquad, with no forwarded environment.

```sh
termsquad sandbox quota
termsquad sandbox run --max-minutes 8 --artifact export -- bash experiments/nexus/run.sh
```

The runner uses the original spike's PTY helper. Review the returned JSON and test totals. Confirm cleanup before launching another job. Stop and investigate if TermSquad reports an uncertain job state.
