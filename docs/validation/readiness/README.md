# Claude and CheaperInference readiness

Automated tests exercise the two-provider path without a login, a real key or paid requests. The [manual retest](#manual-retest-on-5558b9b) used a private validation build in a separate guest. The default artifacts remain blocked. The offline executable replaces all origins with loopback fixtures. No environment variable enables live routing.

## Changes and evidence

- The [CheaperInference API reference](https://www.cheaperinference.com/api-reference) advertises model types, feature tags and endpoint lists. The authenticated catalog request filters text and streaming. The adapter requires a text entry with `tool-use` and `/v1/messages`. A capability tag does not establish that a specific request will work. The old synthetic tools boolean alone no longer qualifies a CheaperInference model.
- CheaperInference Messages requests set `X-CI-Model-Lock: 1` to prevent model substitution. The provider can still select infrastructure for the requested model. Only its own key is attached. No incoming authorization, cookies, OAuth capabilities or routing overrides are copied there.
- [Anthropic's gateway protocol](https://code.claude.com/docs/en/llm-gateway-protocol#request-headers) describes subscription request headers. A synthetic transport captures the final Messages and count requests in memory, without connecting. The native HTTPS path requires the exact API host, a single bearer header, the tested API version and an OAuth capability. It preserves beta values and rejects mixed credentials. This validates request construction only. It cannot establish the exact shape of a live request, billing, eligibility or authorization.
- [Contract tests](../../../gateway/validation_test.go) failed against the earlier adapter. The protected mock flow remains separate from the HTTPS path. No OAuth values, transcripts, keys, account details or response bodies are needed for the readiness report.

## Remote checks

The [preflight](../../../qa/preflight.py) uses a temporary HOME and a separate empty profile. It checks the pinned CLI, the presence of the official subscription login option, logged-out status, swap, terminal availability and direct HTTPS. It only requests public metadata and never follows redirects. A nonzero exit indicates missing prerequisites. A TTY or HTTP response alone does not establish privacy or usable authentication.

The [guest report](preflight.json) found a clean Claude Code 2.1.354 profile, no swap, no controlling terminal and DNS failures for all five tested hosts. npm installation succeeded separately. Do not start login in the batch job. Its stdout and stderr are returned to the coordinator. An automated PTY is suitable for fake values only. Keep the product disabled while these requirements remain unresolved.

Run the following on fresh remote snapshots only.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh pair
termsquad sandbox run --artifact export -- bash qa/run.sh main
```

The original pair fixture installed one external catalog row and switched from Claude to CheaperInference and back in the same conversation. [Pair evidence](pair.json) includes the observed picker events. The [broader regression](main.json) retains the pre-existing Command Code mock only. No Command Code account is needed. The pair job `520fffcd-fb8b-49a8-99cd-f19bb621d71f` ran Go tests with the race detector. The earlier combined job `c981f397-c1ae-4c69-9a93-5c4972ea14e7` completed all 13 main checks and the routing check, then returned the preflight failure code 2. Neither result qualifies as a live test.

## Provider menu and catalog follow-up

The [offline regression results](provider-menu.json) record the current pair and main runs. Reproduce them with the commands above. Both used Claude Code 2.1.354 in isolated Linux guests. Both passed nine Node tests, the Go tests and Go vet. No live catalog, key or login was used.

- Pair job `c6879adf-2f1d-47ab-a7e1-da1767e6eba7` supplied three distinct compatible IDs, one duplicate and one entry without tool use. The native picker displayed the three eligible rows. A single conversation moved from Claude through all three and back. Each turn checked the exact model ID and synthetic credentials at the receiver (`auth`), previous context (`prior`) and destination ports (`markers`). Port 19000 represents Claude and 19001 represents CheaperInference.
- The [mod dialog](https://code.claude.com/docs/en/plugins/mods/events) accepts up to four choices on the pinned version. The interactive test refreshed the catalog, opened connection guidance for the disconnected provider, cancelled a disconnect and then confirmed it. The direct disable and enable shortcuts removed and restored all three rows. Management and status commands caused zero observed inference calls. The status line rendered `10 in / 3 out` after the first mock turn.
- Main job `5a5c8e35-4634-4556-a39f-8a21549330b6` passed all 13 regression checks and the independent routing check. The two external mocks advertised the same ID under different provider names.

## Streaming speed follow-up

The pair run `91a49b33-c6d6-4c3c-b8b9-92422337cea2` paced two synthetic content deltas 350 ms apart. The CLI displayed the ten-block TPS bar and both token counts for the initial Claude turn, the first CheaperInference turn and the return to Claude. The fixture checks the rendered status after a full terminal redraw. Synthetic timing exercises the display only. It cannot establish real provider performance.

The main run `22894771-2f24-48e9-b706-d0dac503b88d` passed all 13 checks and the routing check with the Go unit tests run under `go test -race ./...`. Both jobs passed all ten Node tests. [Gateway tests](../../../gateway/speed_test.go) cover partial frames, unusable samples, isolation, overlap and the exclusion of time after the last usage delta. Concurrent responses with the same session, model and output count cannot be distinguished by those fields alone. The value represents the last completed stream observed by the gateway.

Pair run `19a5e93f-3aa7-452d-a334-c1278b57f63b` checked the revised 50 TPS scale. The fixture reported 30 output tokens over roughly 400 ms. Claude Code displayed `█▒░░░░░░░░` with the numeric rate and both token counts on the initial Claude turn, the first CheaperInference turn and the return to Claude. The unit tests cover partial blocks, full blocks and rates above 500 TPS.

## Original CLI first

The [signed-out rehearsal](private-check.json) tests a fresh profile that exists before setup. Reproduce in a disposable snapshot with `termsquad sandbox run --artifact export -- bash qa/run.sh private-check`. This fixture has only loopback during CLI execution. It verifies the original CLI's profile directory before installation and through the launcher, preserves an unrelated preference across setup and uninstall, and rejects an inherited synthetic API key. The `official_login` field checks the help option only. The `subscription` field checks the configured login method only. Neither indicates an authenticated account.

The [gateway test](../../../gateway/pair_test.go) uses an in-memory HTTP transport. It checks the destination, model and credential separation for Claude → CheaperInference → Claude, rejects an unauthorized switch and rejects Command Code and keyring operations. The separate offline picker test uses local simulated providers. Neither test sends a credential to an external server.

The [private preparation script](../../../qa/prepare-pair.sh) is for an independently controlled, disposable Linux terminal with a clean source snapshot. It refuses batch input, checks connectivity before the handoff and reserves a dedicated profile. The validation binaries are bound to that guest home at build time. The ordinary build stays disabled. The offline build remains loopback-only. A path check does not protect against arbitrary code running as the same user. The private build requires confined tools, a clean project, no extra integrations, no swap and a private terminal. Only CheaperInference can be added, with an in-memory key that must be re-entered after restart.

**Network and login follow-up.** The original guests failed to resolve all five hosts. A fresh guest with public outbound access reached the API hosts and the public catalog. The automated request to the Claude web page received a browser challenge, so the automated preflight still reported a failure. The original CLI accepted browser sign-in in a separate user terminal. Its status reported a subscription in the same dedicated profile before and after installation. This initial check covered login only. The later manual test below covered the catalog and first turns.

## Terminal provider menu

The [menu checks](occ-menu.json) used synthetic credentials and the original CLI. Reproduce with the `main`, `pair` and `private-check` jobs above. Setup and the installed `occ` command use the same menu. The tests exercise provider selection by number and by name, retry after a native selection, blank input, hidden key entry, a pre-existing command, and removal. The private rehearsal accepts only CheaperInference and skips key entry. The broader fixtures exercise the controller and mock catalog, including Command Code. The connection guidance inside Claude Code points back to the terminal. No slash command receives a key.

## Returning to Claude

The first manual check reached Claude, connected the authenticated CheaperInference catalog and received a DeepSeek response after a picker change. The picker returned to Sonnet in the same session, but the next turn failed with HTTP 502. The earlier gateway collapsed connection failures, provider errors and unsupported response formats into that code. The upstream status from that turn is unknown.

The [Anthropic troubleshooting guide](https://platform.claude.com/docs/en/build-with-claude/thinking-troubleshooting) describes a missing thinking signature as an invalid request. A synthetic external stream with an unsigned thinking block reproduced the failure on Claude Code 2.1.354. The native fixture returned 400, which the old gateway turned into 502. It received the same return turn four times during the observation window. This demonstrates one cause of the symptom. The original provider error was never recorded.

In the first local rejection test, the CLI submitted another request containing the prior conversation without the reasoning block. The launcher now sets `CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE=1` to disable the [documented retry without earlier thinking](https://code.claude.com/docs/en/llm-gateway-protocol#retry-unchanged-then-without-earlier-thinking). This setting requires Claude Code 2.1.334 or later.

The [initial blocking tests](return.json) and [opt-in tests](consent.json) document earlier builds. The current build handles compatibility automatically. Setup opens the provider menu without asking about reasoning. The gateway no longer stores a preference or marks sessions as permanently incompatible.

After verifying the session and destination, the gateway adapts only mixed conversations sent to Claude for Messages or token counting. A later user text message marks a prior turn as complete. Tool results alone do not. Only unsigned thinking from completed turns is omitted. Signed thinking, redacted blocks, text and tool exchanges stay in place. The gateway refuses to empty a message or change an unfinished tool turn. A nonempty signature can still be rejected by the provider. Uninstall still requires explicit approval before migrating a session.

To reproduce the automatic return test with mock providers, run `termsquad sandbox run --artifact export -- bash qa/run.sh unsigned`. Repeat with `pair` for the ordinary five-turn conversation and `retirement` for the separate migration and removal test.

The [automatic return checks](automatic-return.json) passed on Claude Code 2.1.354. The native mock received the prior exchange without the synthetic unsigned reasoning. The transcript retained that reasoning and the return completed without a retry notice. The ordinary conversation completed all five turns. The removal test preserved history and waited for the user's next message before sending a turn.

## Manual retest on 5558b9b

**Passed for one live conversation on Linux, 2026-12-26.** The operator used Claude Code 2.1.354 and the native `/model` picker to switch from Claude to CheaperInference (`deepseek-v4.1-flash-1214-ultrafast`) and back to Sonnet 5.6. DeepSeek and Sonnet each completed a shell command. Sonnet understood a follow-up that depended on the preceding exchange and explicitly referred to the earlier subject. The return completed without a visible 502 or retry notice.

**Coding follow-up.** The first turn reported a Python calculator, a test file and five passing tests. After the operator selected Sonnet 5.6 through `/model`, Sonnet reviewed the existing operations, ran a shell command and reported adding exponentiation and two tests. It reported seven passing tests in total. The conversation continued without a visible gateway error or a restatement of the implementation.

**Session persistence passed in one manual test.** The operator confirmed closing Claude Code, reopening it and restoring the same conversation with `/resume`. The follow-up capture showed the prior Sonnet result and the operator selecting DeepSeek through CheaperInference in `/model`. Claude Code showed two file reads and one shell command. DeepSeek reported adding square root support and two tests, bringing the reported total to nine passing tests. This check covered restarting the CLI in the same sandbox. It did not test a gateway or machine restart.

**Auto Mode limitation.** During the DeepSeek turn, Claude Code warned that server-side action review was unavailable and that actions requiring review would prompt for approval. The footer still showed Auto Mode as active. The gateway forwards the native beta header only to Anthropic. The external route has no verified support for the [server-side review protocol](https://code.claude.com/docs/en/llm-gateway-protocol#feature-pass-through). The warning alone does not establish which part of the exchange failed or whether native Claude turns are affected.

The coding captures do not identify the model that created the files. The file contents and test results were not independently checked. These observations come from the operator's confirmation and screen captures. No transcript, screenshot, account data or request payload is included. The test did not establish the upstream cause of the earlier failure, billing attribution, contractual authorization or compatibility with other models.

## Authenticated test procedure

1. Verify [network access](https://code.claude.com/docs/en/network-config) and an independent human terminal with no assistant visibility or recording. Verify with a harmless marker first. Do not forward the owner's environment, OAuth material or secrets into a job. Do not export artifacts from a credentialed guest.
2. Use a fresh isolated profile, the tested unprivileged user, protected launcher, sandbox and memory-only key path. Recheck confinement and endpoint pinning before enabling a dedicated validation build. Never point the offline fixture at real services. Do not use the mock helper, a global Anthropic API key or a copied login.
3. Before installing the launcher, the user completes [official subscription sign-in](https://code.claude.com/docs/en/authentication) with `claude auth login --claudeai` in the reserved profile. Install the prepared local package with `npx --offline openccmodels setup` from the administration directory. The user enters a restricted CheaperInference key only at the hidden prompt. Keep the same profile. The prepared shell disables command path caching so the next `claude` resolves the new launcher. Verify that path before opening the synthetic project. Stop if it still resolves the bare binary.
4. Confirm the user's spend authorization before inference. Use only a synthetic project and harmless context. Send a short native turn, switch to CheaperInference, verify a small coding task and return to Claude. Check provider-side usage independently. Stop on any unexpected destination, missing identity, incompatible history or missing capability.
5. Keep only a manually reviewed, non-sensitive outcome. End the test session and destroy the guest after the user finishes. Do not publish the package.
