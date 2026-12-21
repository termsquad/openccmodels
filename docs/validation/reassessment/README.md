# Reachability review of spike 4

**Keep the technical NO-GO for fully reversible installation with safe resumption. Narrow the credential finding to a conditional exposure.** The previous test at [a49aaae](../isolation/README.md) directly ran a process as the client account and recreated obsolete state. Neither action alone established a normal path from the model. This review used the same software and policy with ordinary interactive session files and harmless extension callbacks. No product implementation changed.

## Threat model

The user owns the computer, starts an unmodified CLI and may use existing local integrations. Trust the OS, administrator and CLI runtime. Treat model output, repository data, commands and tool arguments as untrusted. A user intentionally installing a malicious program, or an already compromised login account, is outside the proposed product guarantee. Invoking already enabled extensions through ordinary model actions is within scope. The program that processes those actions and what it permits matter.

Separate four questions. Can the model request an action? Does it run automatically? Which process performs it? Can the model make that process perform an arbitrary operation using the client identity? A positive answer about a callback does not establish the last capability.

## What happens after removal

The decisive run used a fresh interactive CLI with the native model already selected before setup. A synthetic native endpoint was configured before the first turn and kept a separate test client certificate. The user settings were then extended with the existing picker and the managed gateway policy. Two new conversations used the real `/model` UI to select the two external rows. Each sent a different marker, received a scripted answer and exited normally. The receiver observed translated IDs on the two expected upstream ports. The supervisor learned session IDs from new filenames only. Claude Code wrote the session files.

The test used the previous lab's guarded removal sequence. It installed a temporary deny-all policy in place of its own policy, stopped the gateway, deleted its client private key, restored the pre-test user settings, checked equality and removed the temporary guard. No external model was added to settings after removal. No transcript content was edited. No launch specified a model override. This simulates the proposed uninstall semantics. There is no production uninstaller.

| Normal action after removal | Model at the simulated native receiver | History observed |
| --- | --- | --- |
| `claude --continue` | `occ/cc/shared` | Second session marker, previous answer and follow-up |
| `claude --resume <first-id>` | `occ/ci/shared` | First session marker, previous answer and follow-up |
| `claude --resume <second-id>` | `occ/cc/shared` | Second session marker, previous answer and follow-up |
| Fresh `claude` conversation | Native Claude model | Neither prior session marker |

In the [primary data](resume.json), `setting` remained Claude while the receiver recorded the external IDs and earlier context. The prior answer was a constant. The distinct per-session markers identify the conversation. The [default-model repeat](resume-default.json) observed the same three destinations and IDs with no explicit native model in the original settings. That earlier instrumentation checked only the final message for the new prompt. Two follow-up flags there were false. The primary run checked the whole Messages array and confirmed all three.

This behavior agrees with [Claude Code's model selection on resume](https://code.claude.com/docs/en/model-config#which-model-a-resumed-session-uses) and the [CLI reference](https://code.claude.com/docs/en/cli-reference). A saved session normally retains its model, subject to documented exceptions. The simulated direct server accepted all test IDs to capture the request. The evidence establishes delivery to the configured native destination. It says nothing about acceptance, inference, billing or retention by Anthropic. A remote rejection after receipt would be too late to protect the context. No automatic transfer was observed merely because the lab removed configuration. The user had to resume a conversation, an expected product operation.

## Extension evidence

The marker programs compared their own Linux network namespace to the one hosting the lab CLI. `OUTER_NET` denotes the same isolated lab network as the harness. `INNER_NET` denotes a different network namespace. The marker programs made no network requests and touched no client or provider credentials. This signal distinguishes shell isolation from normal callbacks. It cannot certify every filesystem, process or networking permission.

| Model-requested action | Prior authority | Observed result |
| --- | --- | --- |
| Read an ordinary project file | Trusted fixture workspace, no test extension | Read returned the file marker. No extension marker appeared. |
| Same Read with a user hook | A fixed `PostToolUse` handler already configured | The handler ran in `OUTER_NET` without a confirmation during the action. |
| Same Read with a plugin | An operator explicitly loaded a local plugin with the same event handler | Its handler ran in `OUTER_NET` without an additional confirmation. |
| Call MCP marker, default permission | An operator provided the local server with `--mcp-config` | Server started in `OUTER_NET`. The tool was listed. The terminal showed permission and proceed text with yes/no choices. No call marker or returned value was observed without approval. |
| Call MCP marker, prior tool grant | The exact fixed tool had been preauthorized | The handler ran in `OUTER_NET` and Claude Code returned the marker to the mock without further input. |
| Bash tool | Only the fixed check command preauthorized | The result carried `INNER_NET`. |
| Delegate to a subagent | Fixed Bash command preauthorized, Agent explicitly granted in one of two trials | Both produced the child task and an `INNER_NET` tool result without further input. No outside shell execution was observed. |

The tests used default interactive permissions and disabled deferred tool loading so the MCP function appeared in the model's tool list. The local server's startup observation and actual tool invocation are recorded separately. In [permissions.json](permissions.json), `choices` records word matches from the terminal. The narrow `approval_ui` detector expected different wording and missed the MCP prompt. The case name `child_confirmed` denotes a planned confirmation if prompted. Both child cases recorded `manual_confirmation=false`. The two child runs used the same workspace. These are observations under this profile, not a general rule about permission prompts.

A matching tool call can trigger code outside the shell sandbox after prior trust. The fixture chose the executable and allowed behavior in advance. The model chose the event or named operation. It did not supply arbitrary executable code, install an extension, gain the client's identity or request inference independently in these cases. No end-to-end credential compromise was demonstrated. A preauthorized general-purpose host tool would change that threat model. The same-UID control from [spike 4](../isolation/security.md) remains relevant evidence about the consequences of granting such authority.

These conclusions are scoped to interactive sessions. [Workspace trust for hooks](https://code.claude.com/docs/en/hooks#workspace-trust) and [project MCP approvals](https://code.claude.com/docs/en/mcp#project-scope) differ for non-interactive use. The operator supplied the server directly in this test. Project discovery and first-install trust were not tested. See also [plugin trust](https://code.claude.com/docs/en/plugins#security-and-trust), [sandbox coverage](https://code.claude.com/docs/en/sandboxing) and [subagent permissions](https://code.claude.com/docs/en/sub-agents).

## Recommendation before more implementation

1. Keep the existing credential requirements. Treat a general-purpose unconfined integration that lets an agent choose arbitrary operations as incompatible unless independently isolated. An already authorized fixed-function callback is a separate risk class. The tests do not justify assuming a model can operate any same-user process or treating all such processes as harmless.
2. Keep the release blocked on the demonstrated session behavior. Restoring settings and deleting credentials cannot by themselves make historical external IDs safe. The next design question is whether a supported mechanism can invalidate or remap those IDs **before** dispatch for all normal resume paths, with no silent provider switch, transcript editing or leftover machine policy. A user-selected model override is a recovery action, not an automatic guarantee.
3. No new implementation spike is recommended until a supported candidate or an explicit change to the promised removal behavior is identified. Existing authenticated usage, OAuth conditions and provider terms remain separate and untested.

## Evidence scope

All inference traffic stayed in fresh TermSquad Linux network namespaces with loopback only. Claude Code 2.1.354 ran in a PTY with the fourth spike's managed policy during installation, synthetic providers, scripted Messages tool requests and a fixed test identity supplied by an [API key helper](https://code.claude.com/docs/en/llm-gateway). This tests capability and authorization paths under controlled inputs. It does not estimate how often a model would choose them. No production settings, account, real inference, tokens or user data were used. The four previous spikes are unchanged.

The [QA fixtures](qa/run.py) instrument copies of the previous mock and supervisor only inside disposable guests. They are restricted to reviewed, fixed programs. The privileged supervisor prepares files in the synthetic user's tree. Never use live commands, real projects or a workstation. From the repository root, with the [spike 4 prerequisites](../isolation/benchmarks.md) and no environment forwarding, use separate clean snapshots.

```sh
termsquad sandbox run --artifact export -- python3 docs/validation/reassessment/qa/run.py resume
termsquad sandbox run --artifact export -- python3 docs/validation/reassessment/qa/run.py permissions
```

The two modes each return their own `results.json`. Check the recorded receivers, identity of the earlier session, tool results and namespace markers. A successful process exit does not establish a safe result. The first exploratory run with an implicit default is supplemental. The archived scripts reproduce the explicit native preference and final permissions run.

| Evidence | Remote job |
| --- | --- |
| [Native preference](resume.json) | `05bec3f8-562a-4b3b-bb70-1ae9e2fdda5a` |
| [Implicit default](resume-default.json) | `5e96be02-c9b4-4fd5-a66b-4e5049c82880` |
| [Permission checks](permissions.json) | `5cdde16a-6438-4523-ada9-d33e89163014` |
