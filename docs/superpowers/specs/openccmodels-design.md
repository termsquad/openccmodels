# OpenCCModels

Your favorite models, in Claude Code.

## Product design

An English-language MIT extension for the original Claude Code terminal on macOS and Linux. The intended installation is `npx openccmodels setup`, followed by normal `claude` launches. The user keeps the original Claude subscription, picker, permissions, tools, MCP and conversation. Claude Code alone manages Anthropic authentication.

The proposed TypeScript mod contributes provider-qualified, dynamically discovered models to native `/model` using session settings. Only exact selected mappings may dispatch to an approved provider endpoint. Rebuild external authentication headers from scratch. Pass native requests unchanged. Never silently change model or provider, drop history, forge reasoning signatures or weaken managed restrictions. Block ambiguous routing, including loss of the router. A failed hook alone cannot enforce this invariant. Avoid gateways, TLS interception, wrappers, binary edits and credential forwarding.

Local `/providers` and `/status-line` menus must use no inference. Use native sensitive plugin options for keys, guiding the user to the secure `/plugin` dialog if necessary. Warn without a confirmation prompt that changing providers can share history and tool output. Pin the CheaperInference model and disclose that internal serving infrastructure may vary. Command Code requires eligible API access and a stable opaque conversation identifier. Refresh catalogs at most once per 24 hours automatically, with manual refresh. Store only nonsecret preferences and metadata locally.

The compact native status line defaults on. Preserve custom lines unless replacement is approved and make restoration possible. Show provider, model, context, cost, generation-only TPS, prompt cache and balance or quota. Distinguish settled charges, estimates and included usage. Show N/A for unavailable data. Disabling the line must leave routing intact.

## Decision boundary

Prove safe routing before product work. First use isolated mocks, then, only with separate authorization and private interactive access, test Claude → CheaperInference → Claude in one conversation. Defer all other product work. A global gateway setting would change the native authentication boundary. A custom harness would abandon the original picker. Neither is an acceptable fallback.
