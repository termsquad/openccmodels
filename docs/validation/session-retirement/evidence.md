# Evidence for the session retirement decision

[Decision and proposed flow](README.md) · [Primary observations](migration.json) · [Test cases](qa/cases.py)

## Primary run

A clean TermSquad Linux guest ran the stock Claude Code 2.1.354 interactive terminal, Node with Claude Agent SDK 0.3.354, and the original Go gateway with a test-only request gate. The terminal used the same temporary identity helper as the preceding review. All traffic during the tests was isolated to loopback. Native and external endpoints were synthetic. Each conversation contained distinct fixed markers. No fixture ever submitted real user content.

| Observation | Result in the exported evidence |
| --- | --- |
| Native control N and two external conversations A and B | Three SDK entries. A selected CheaperInference, B selected Command Code using the original picker. Both API mocks returned model ID `shared`. |
| Attribution | Both picker events named the exact external route, with the correct session ID. Every recorded gateway request during creation matched the appropriate session and route. The user default at the start of B was still A's choice. |
| Read-only inventory | All three SDK entries lacked an explicit model field. Neither external alias was found in the SDK message view even with system messages included. Both external assistant model values were `shared`. The read-only scan made zero mock requests and left the SHA-256 snapshots of all top-level fixture transcripts unchanged. |
| No grant | Attempting to resume B returned exit code 1, with no timeout, no mock dispatch and no history change. The same check passed while A had migrated and B was still pending. |
| Separate grant for A, then B | Each exact `--resume <id> --model claude-sonnet-4-6` launch received a synthetic next user message. The CLI made no pre-prompt dispatch. Each native mock request carried the correct original conversation marker, prior answer and new user marker. No other session file changed. |
| SDK after the turns | Each original external ID gained a native assistant reply under the same local session ID. Four records became seven in each SDK view. This is an observation about the fixture, not a required count. |
| Removal | The launch guard was active, then the service stopped and its client key was removed. Original user settings were restored before the test policy was removed. Every transcript exactly matched its pre-removal bytes. |
| Subsequent normal use | `--continue` selected B. `--resume` selected A and B independently. Three of three used the direct native mock and carried the matching original marker, earlier reply, migration message and follow-up. There was no model override, transcript patch or gateway in those launches. A fresh session also used the native mock. |

The tests compared every original top-level JSONL file byte-for-byte as a prefix after changes. Claude Code appended its own normal session records. The test read files only inside this disposable lab and never rewrote them. File contents, hashes, session IDs, credentials and prompts are absent from the exported observations. This covers the full recorded bytes of these short conversations. It cannot establish preservation of every historical format, attachment, side file or compacted context. Claude Code's [retention policy](https://code.claude.com/docs/en/settings-reference#cleanupperioddays) can trigger a background sweep when a session starts. Treat old or unverified records conservatively.

## Alternative mechanisms

- [Offline test](offline.json). With the gateway stopped and endpoint still pinned, a launch override and a full ID via `/model` produced no mock traffic. The resume-time SessionStart events did not supply a model and no new native reply appeared in the SDK. No reliable offline proof of conversion resulted.
- [Blocked routing diagnostics](diagnostics.json). With a live gateway refusing all forwarding, the request after a flag-only launch still selected external slot 1. The full-ID slash command tried a native request which was denied. Its next resume still selected external slot 2. This only tests a denied command. In separate explicitly authorized native turns, subsequent unforced attempts requested native slot 0 for both conversations. Synthetic diagnostic turns can add records even on errors. They must never be injected into real user conversations.
- [Confirmed alias switch](alias.json). The interactive `/model sonnet` command emitted PostModelSwitch for Claude and exited cleanly without a prompt or any gateway dispatch. A subsequent unforced resume attempted the old external slot 1. This is stronger evidence than a failed model validation. Changing the picker alone is insufficient in the tested version.
- [Temporary allowlist](list.json). A lab-owned managed `availableModels` restriction limited the choice to the configured native model. A subsequent prompt tried native slot 0 even without user consent for that move. The gateway refused forwarding. After that denied synthetic turn the next route was still native. The [no-turn control](alias.json) simply opened and closed the session under the restriction. After lifting it, the old external slot 2 returned. The allowlist can redirect a request, and opening a session under it cannot establish a lasting migration. All of these attempts stayed inside the lab gateway. The unconfirmed alias attempt in the allowlist run is excluded from the command-switch finding.

## What the controls do

The [test-only Go instrumentation](qa/observe_go.py) runs on a temporary copy. It retains the original model and destination allowlist, mTLS and credential separation. Slot 0 is the native mock, 1 and 2 are the two external mocks. A protected private state file permits fixture creation, blocks outgoing requests or admits only native requests matching the single approved test session. Its missing or unreadable state blocks dispatch. The guest supervisor sets the state, with no tool-controlled grant endpoint. A temporary file held only synthetic session references and route outcomes. The exported receipts contain match booleans. Nothing from this instrumentation is installed in the repository gateway.

The [Linux policy](../isolation/security.md) was preserved during normal launches. Only lab-owned settings were changed. The transition first blocked launches with `allowedProviders: []`. During an authorized turn the original pin and sandbox remained active, with the extra gateway filter. This is a fixed single-user lab. There is no proof of stable storage across crashes, a secure approval UI, authentication of arbitrary session headers, protection against a compromised trusted client or correctness under concurrent writes. The session ID is a correlation key. Keep mTLS, process isolation and trusted consent independent of it. The temporary grant applies to a session during the test interval. A real implementation must also handle expiry, retries, delayed traffic and auxiliary requests.

## Reproduction

Use a fresh disposable TermSquad snapshot from the repository root, no forwarded environment or mounted profile. Never run this privileged fixture on a workstation or arbitrary checkout. It reuses the [previously pinned lab](../reassessment/qa/run.py), guest-only package downloads and [OS prerequisites](../isolation/benchmarks.md). The fixture supervisor assumes reviewed programs and a fresh directory tree. Only the primary reproduction is packaged here.

```sh
termsquad sandbox quota
termsquad sandbox run --artifact export -- python3 docs/validation/session-retirement/qa/run.py
```

Require exit 0, remote cleanup confirmation, `completed: true`, successful checks for both original histories, both blocked states and all normal reopens. The runner returns the primary source and an aggregate `results.json`. The archived reference is named `migration.json`. The other files are evidence from separate diagnostic runs.

| Run | TermSquad job |
| --- | --- |
| Offline | `f74fb233-89c0-4972-8e49-0c5306d5a8f0` |
| Diagnostic controls | `5084054f-3309-493f-94b6-025632e58778` |
| Clean consent and removal | `ff03621a-78ef-48fc-98ed-089a33b95430` |
| Temporary allowlist | `c48c02db-ed31-4cc1-99e4-f4e1927e77c7` |
| Confirmed alias and no-turn control | `c48c02db-ed31-4cc1-99e4-f4e1927e77c7` |
