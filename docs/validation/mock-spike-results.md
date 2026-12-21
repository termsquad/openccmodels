# Mock spike results

**Decision: NO-GO.** Claude Code 2.1.353 on Linux with synthetic API-key authentication. No real subscription, provider accounts or paid inference. The [machine-readable observations](results.json) record the actual destination, model marker, authentication class, stream flag, tool evidence and CLI status. The `exit` field belongs to Claude Code. A successful response from the wrong mock fails the suite.

## Procedure

The runner uses the documented [demo environment](https://code.claude.com/docs/en/env-vars) for offline UI testing. This skips first-run onboarding. It does not validate interactive account access. The development mod loads with `--plugin-dir`. A PTY accepts trust only for the fresh synthetic project. Actual requests run in a new loopback-only network namespace. A and B have independent ports and distinct test keys. No TLS interception is involved.

A pre-mod control sent the external ID to A, failing the expected B assertion. The active mod changed that headless result to B. The first fault matrix and the final run both reproduced the wrong-destination cases. The final run additionally verifies a tool's returned file content and stream cancellation. The final test executable exits 1 intentionally on violated requirements.

| Check | Result | Observation |
| --- | --- | --- |
| Plugin validation, generated declarations | PASS | Real CLI validation passed and interactive loading generated build-specific types. |
| Local command | PASS | `/spike-check` returned a marker with zero HTTP calls to either server. |
| Effective settings contribution | FAIL | No dynamic row in the native picker. A diagnostic run recorded an effective settings change, which was insufficient for the picker. |
| File-backed control and save | PASS | Native rows remained visible. A temporary user-level entry was selected with Enter and persisted. |
| Interactive inference after selection | FAIL | The PTY showed a login notice. Neither endpoint received a request in the test window. |
| Native and external headless turns | PASS | Native model and marker at A. Rewritten model and external marker at B. No cross-marker match. |
| Streaming and tool loop | PASS | Claude Code consumed SSE and returned the synthetic file content to B after a Read call. |
| Error, redirect, cancellation | PASS | A provider error ended unsuccessfully with traffic limited to B. A redirect to A was not followed. SIGINT closed an active stream. |
| Unknown ID, simulated missing key and disconnect | PASS | Denied locally. The latter two are controlled deny branches, not real credential lifecycle tests. |
| Single throw, malformed response, timeout | PASS | Registration error handling prevented dispatch in these cases. |
| Double failure | FAIL | Original external ID at A with native marker. |
| Broken or absent mod | FAIL | Explicit external ID reached A in both tests. |
| Saved external model without mod | FAIL | Both the picker-created default and an independently seeded default reached A. |

## Boundaries

The offline UI result supplies no proof of same-conversation provider switching. The native test checks the observed model, key class and destination, not byte-for-byte equivalence of all engine traffic. The tests observe only the requests issued by this build in these scenarios. No separate token-counting flow or complete auxiliary-request inventory was established.

After the mandatory safety failure, further product investigation stopped. Live disable/reload during an active conversation, resuming a saved transcript, managed policy behavior, macOS, subscription authentication and live providers remain unverified. Restarting with a saved default is a separate scenario from resuming a transcript. Do not interpret unavailable results as passes.

The final report contains 23 assertions, 16 passed and 7 failed. Five failures show unintended dispatch to A. The provider-error case produced four sends to B. The assertion checks destination and final failure, not exactly-once billing.
