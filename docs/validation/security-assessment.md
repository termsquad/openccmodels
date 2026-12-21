# Routing boundary

## Required invariant

An external model request may reach its selected endpoint with that provider's credential or fail locally. It must never reach the native endpoint, even if the extension cannot run. A downstream rejection would already be too late because the request would have left the machine.

## Counterexamples

In an isolated API-key session, mock A stands in for the configured native destination. Mock B is the selected external endpoint. Both run on loopback. The model marker is `openccmodels/mock/test`. A successful rewrite sends only the provider model ID `test` to B.

1. With the mod active, make the routing callback throw and its registration-level error handler throw as well. A receives the original Messages request, including the external model identifier and the synthetic native key. The CLI reports a successful synthetic response.
2. Select the file-backed external entry with Enter in the real picker, confirm that Claude Code writes it as a default, then start a new headless request in the same home without the plugin. A receives that external identifier without an explicit model argument.
3. Starting the CLI with the external ID and an absent or broken mod also dispatches to A.

The double failure is independent of writing picker rows to disk. A process-local check inside the same mod cannot protect a request when the engine skips that mod. These observations agree with [documented hook failure behavior](https://code.claude.com/docs/en/plugins/mods/events#handle-a-hook-that-fails). See also [picker persistence](https://code.claude.com/docs/en/model-config) and the [engine HTTP interface](https://code.claude.com/docs/en/plugins/mods/reference).

## Interpretation

This is evidence of incorrect destination selection. No real token was used or observed. Neither mock saw the other mock's synthetic key in the checked requests. The experiment cannot certify OAuth isolation, behavior on a subscription, or privacy in the presence of unrelated plugins. A contains no Anthropic service and cannot reproduce its authorization checks. The protocol is deliberately synthetic.

The test-only callback assumes exactly two known loopback ports and synthetic models. Its native prefix test, fixture credential, injected faults and trusted folder are specific to this lab. Do not copy this code into an installed plugin. The test namespace supplies isolation, not a deployment mechanism.

## Limits of the assertions

Cross-marker checks cover parsed POST headers and bodies, excluding URLs and other methods. A negative dispatch assertion can accept a generic 403 or, in the restart test, an unrelated failed process with no mock events. Those cases only support a claim about the observed absence of sends. They cannot establish why the engine stopped. The NO-GO depends on five positively observed wrong-destination POSTs, independently of the denial assertions.
