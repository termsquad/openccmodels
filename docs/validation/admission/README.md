# MVP acceptance review — Linux, offline

**Conditional GO for the supported mock workflow. NO-GO for real activation or distribution.** Keep PR #1 in draft. A user can run the original executable through the per-user `claude` launcher, select models and continue the same registered conversation. Child conversations cannot be used for inference. The product still has no live provider validation, verified production credential store or general recovery path for unknown external histories. Those technical limits stand independently of Anthropic's terms.

## Session decision

The [SessionStart contract](https://code.claude.com/docs/en/hooks#sessionstart) reports how the session started. It supplies the current session ID and no documented parent ID. In Claude Code 2.1.354 a fresh interactive start reported `startup` and the model. A headless start could omit the model. Reopening the parent reported `resume`. A CLI fork reported `fork` without a model. An interactive branch reported `fork` with the **child's** effective model, which changed under the conflicting project setting. None supplied a verifiable parent ID. Time, directory, title and the last active session are unsafe guesses across parallel sessions.

The [previous control](../profiles/README.md) sent CheaperInference history to the native mock through both a fork and a branch. Before this change, the new Go regression test also observed one upstream hit on the first unregistered request. The MVP therefore denies child inference instead of tracking ancestry.

1. The existing hook checks the event name. Only `source=startup` can authorize a fresh ID via the separate mTLS control certificate. The gateway rejects duplicate registrations, malformed IDs and unknown nonempty models. The inference certificate cannot register IDs.
2. An unused start lives in RAM for up to 30 minutes. This bounds stale authorizations without a background task. Restart or a removal freeze drops unused starts. A first turn delayed beyond this window requires a new start. If the hook supplied a model, its provider constrains the first request. Headless startup without a model permits the first recognized route only for that explicitly registered ID.
3. Before dispatch the gateway converts a fresh start into the existing persistent provider record. The interactive picker can consume it first through the matched prepare and selection events. Neither an isolated switch nor a pair for an unknown ID creates a record. Stored bindings survive restart. A duplicate startup cannot replace one.
4. Unknown IDs fail before credential lookup or dispatch, including token counts. A missing hook cannot turn an unknown ID into a new conversation. Resume, fork, compact and clear never enroll IDs. Normal resumes use the existing record. A new ID from `/clear` is unsupported. Frozen migration still requires the separate, one-session native grant.
5. The hook warning is advisory. Claude Code may create a child transcript even when the gateway refuses the turn. Use `claude --resume <original-id>` to return to the parent. Do not rely on `--continue` to skip a rejected child. If an unregistered copy contains external responses, uninstall can remain pending indefinitely. There is no automatic conversion, history edit or inference to resolve it.

The trust boundary is the pinned harness, its installed hooks and the confined tool profile. The signal is not cryptographic proof of user intent. A process with unrestricted access to the user's control key can impersonate the controller. An unconfined caller that deliberately selects the separate profile and bypasses the launcher can route around the gateway. The test retains this negative control. Do not export `CLAUDE_CONFIG_DIR` globally. Existing lab records from earlier builds are not retroactively certified. Use clean disposable profiles.

## What wrote daemon.json?

A [one-off observation](daemon-observation.json) in guest `e9a75ac5-d1d7-46f3-8307-4abcbcabfc7f` watched only the synthetic default profile directory with Linux fanotify. The lab supervisor matched the close-after-write PID's `/proc/<pid>/exe` by file identity against the original CLI. The product needs no tracing privileges. No event was seen during the 15-second stock-only window. After resuming the separate profile, one write to the exact default path matched **the original Claude Code executable**. This identifies the executable, without determining which internal task triggered the write.

The file was an empty JSON object (`{}`, two bytes, mode `0600`). No other observed file changed. Stock resume retrieved only stock context. We observed no disclosure, settings change or loss of functionality in this fixture. Byte-for-byte preservation is false. These results do not establish behavior with an active daemon, an existing nonempty file or real login state. No file was restored, hidden or removed to make comparisons pass. The ordinary profile regression continues to report this delta.

## Acceptance matrix

All passes refer to synthetic credentials on Linux x86-64, a loopback-only network and the pinned official binary. The elevated test supervisor prepares the guest. The installer, launcher, CLI and gateway run as an ordinary account. All 13 main checks, seven launcher checks and 17 routing checks passed, including expected failures of deliberately unprotected controls. The profile and migration suites passed separately.

| Criterion | Result and boundary |
| --- | --- |
| Setup and reversible installation | Passed with a local npm package, repeated setup, occupied launcher path refusal, clean uninstall and original executable checks. Requires an earlier free PATH location, Node with execve and the tested sandbox prerequisites. |
| UI and session continuity | Native picker completed Claude → CheaperInference → Command Code → Claude with prior markers in one conversation. Provider menu and status toggle used no inference. Context, cache and output tokens use local input. Billing and reliable generation speed are unavailable. |
| Provider integrations | Mock routing, credential separation, catalog cache tests and redirect refusal passed. Real API schemas, plan eligibility, scopes, capabilities, usage, limits and billing remain unverified. Provider management actions have partial end-to-end coverage. |
| Streaming, cancellation and tools | Passed paced SSE, upstream cancellation, four simultaneous CLI calls, ordinary reads, confined Bash and tool results. Arbitrary MCP, plugins, hooks, subagents, compaction and reasoning compatibility remain outside the verified set. |
| Agent isolation | Tested tool attempts could not read either settings file, access the client identity, write protected state or use the listener. Secret scan and management certificate separation passed. RAM-only keys disappear on restart. Secret Service and systemd user activation were disabled in the guest. |
| Routing and resume | Launcher preserved tested project settings. Provider mismatches failed closed. Ordinary stock resume paths could not retrieve dedicated conversations. Deliberately sharing the profile with a direct launch reproduced the bypass. |
| Derived sessions | Unsupported. The gateway refused CLI forks, nested forks, `/branch` and background `/fork`, including a project model conflict and attempts to resume blocked children. The background case observed ten seconds before closing the parent and five seconds after. Removing the startup hook blocked a new ID and a resumed child. |
| Outage and restart | No mock received the active turn during the five-second outage window. A listener with the wrong certificate received no HTTP delivery on new or resumed requests. Restart denied external access with lost RAM credentials and allowed a fresh native mock turn. |
| Removal | Pending removal kept the freeze and configuration. One explicit migration preserved the history prefix and completed the next user-authored native turn with no automatic inference. Unknown histories remain a limitation. |
| Other operating systems | No runtime claim beyond Linux. macOS, WSL2 and native Windows remain blocked. |

## Performance

The [latest main run](main.json) measured **13.14 MiB** gateway RSS after the interactive turns and **0 ms** sampled CPU over a two-second idle window. The four-worker burst used **47.05%** of one core over 0.553 s with 13.13 MiB RSS afterward. Service restart through the hook took 192 ms. Memory was above the earlier approximate 11 MiB post-load reference.

Each path used four warmed connections and 400 measured local synthetic requests. Direct vs gateway first-byte times were 2.963 vs 2.688 ms at the median and 4.728 vs 4.066 ms at p95. The paths used different TLS termination and sequential runs. This sample establishes neither a speedup nor a sub-millisecond production bound. Paced streaming delivered the first byte at 3.47 ms and completed at 63.65 ms. The load generator explicitly registered its fixture IDs outside the timed interval.

## Authentication and authorization remain separate

[Anthropic describes how a subscription works with a gateway](https://code.claude.com/docs/en/llm-gateway#subscriptions-and-gateways). An endpoint alone can retain a saved login. A gateway credential or `apiKeyHelper` replaces it for those requests. The synthetic helper therefore cannot validate subscription behavior. Native forwarding would involve the authorization header and OAuth capability. [Non-Claude model routing through a gateway is unsupported](https://code.claude.com/docs/en/llm-gateway).

[Anthropic's credential rules](https://code.claude.com/docs/en/legal-and-compliance#authentication-and-credential-use) prohibit third-party developers from intermediating Claude credentials and routing subscription requests on behalf of users. This design is local, user-operated and has no hosted credential service. That distinction does not establish an exception. Obtain clarification before considering real testing. No OAuth was collected, copied, tested or enabled. The default CLI and gateway still refuse activation.

## Reproduction and evidence

Use one clean remote snapshot per command. The pinned lab builds the installer, runs the Node and Go tests and Go vet, packs locally and starts the interactive fixtures inside the isolated network. No production profile is required.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh main
termsquad sandbox run --artifact export -- bash qa/run.sh launcher
termsquad sandbox run --artifact export -- bash qa/run.sh profiles
termsquad sandbox run --artifact export -- bash qa/run.sh routing
termsquad sandbox run --artifact export -- bash qa/run.sh retirement
```

- The [pre-change observations](before.json) from `2ceeb0e6-615f-4b67-b82a-e43b293bba94` show the headless start fields and both transfers to port 19000. A later tracing attempt in that guest exited 127. Only the independent fanotify run above is used for writer attribution.
- Guest `f59f2258-3a1c-4aef-8785-38347692c221` ran [main](main.json), [launcher](launcher.json) and [retirement](retirement.json).
- Guest `46a9b171-66d4-4008-9145-de0626ff47a8` ran [profiles](profiles.json) and [endpoint controls](routing.json). The combined runs reused installed test dependencies across cases. Each case created a new synthetic home.
- [Gateway regression tests](../../../gateway/session_test.go) cover unknown IDs, token counts, invalid and duplicate registrations, missing models, expiration, mismatched switches and persistence. The pre-change failure came from guest `2a8464bf-64fa-4d28-9b33-cdfb4d37184c`.
- [Profile tests](../../../qa/profiles.py) export hook source, synthetic model, field names and an ID-match boolean. They do not export transcripts, raw hook input, session IDs or credentials. `release_gate` in that file covers profile isolation and child dispatch only. The older routing and launcher suites intentionally include unpinned and shared-profile controls.
