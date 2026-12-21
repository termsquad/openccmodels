# NO-GO for the tested architecture

**Decision:** stop after the mock spike. Do not authorize real inference, request credentials, package the fixture, or continue product development on this routing design.

The native picker can expose a file-backed option and the mod can redirect a streaming Messages request. However, the host can send the original request to its default endpoint when routing fails. A saved external model can outlive the mod. Either counterexample violates the required security boundary. [Evidence](security-assessment.md)

A separate blocker is the absence of a verified private human login channel in the available TermSquad background jobs. Resolving that alone would not change the routing decision.

## Conditions for reconsideration

Seek a documented host-owned model registration and transport contract. Claude Code would need to associate a provider with each external identifier and refuse dispatch before contacting its default endpoint whenever that provider is unavailable, including startup, resume, reload and handler failure. Re-run the negative tests on a build that supplies this behavior. An additional fallible mod hook or warning cannot enforce it.

Retain the original subscription boundary and the original picker. No interception, global base URL redirection in production, copied credentials or control bypass is an acceptable workaround. If independent routing becomes demonstrable, verify a private TermSquad login channel and obtain separate approval for a minimal Claude → DeepSeek → Claude test with an explicit spending limit.
