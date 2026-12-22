# Independent Claude Code profile

**NO-GO for live activation.** In the same project the stock CLI could resume its own conversation, but could not find the OpenCCModels conversation, its CLI forks or its interactive branches. The default profile did not stay byte-identical. Inside the new profile a conflicting project model changed the provider of two derived conversations before the gateway could associate their new IDs with the parent.

## What changes

The command remains `npx openccmodels setup` followed by `claude`. The user launcher still replaces itself with the original executable. The client, setup, plugin operations and uninstall inventory use the same absolute `CLAUDE_CONFIG_DIR` under `~/.local/share/openccmodels-claude`. The installer creates a private directory with an ownership marker. The directory is a sibling of the removable application, so uninstall preserves Claude Code's files and login state. No shell profile, global environment, original history or binary is rewritten. No extra service or gateway change is involved.

The launcher rejects an inline attempt to change the profile. Claude Code documents that it ignores [project and local settings for this variable](https://code.claude.com/docs/en/env-vars). Ordinary project settings still apply. The test compares the default profile files and the global Claude JSON file before and after OpenCCModels operations. It also checks the project settings byte for byte. The only stock launches use the sandbox's synthetic default profile.

[Claude Code manages sign-in separately for each directory](https://code.claude.com/docs/en/authentication). A user would need to sign in separately through Claude Code's official login flow. OpenCCModels does not import OAuth credentials, personal settings, existing plugins or history. The tests used separate synthetic helpers. No real login, subscription use or contractual approval is implied. The [existing restrictions](../../mvp.md#provider-contracts) still apply.

## Evidence

All cases ran on Linux with Claude Code 2.1.354 inside a loopback-only network. Port 19000 represents native Claude, 19001 CheaperInference, 19002 Command Code and 19006 a trusted alternative test receiver. The original CLI has a working endpoint and its own control conversation. A failure to authenticate would invalidate that control. Only classifications, test model names, ports and aggregate measurements leave the guest.

| Action | Observation |
| --- | --- |
| Launcher starts CheaperInference, resumes and continues | The original marker reached only 19001. The default profile stayed unchanged. |
| Launcher uses `--resume <id> --fork-session`, then `--continue --fork-session` | Both generations obtained distinct IDs and kept the earlier context at 19001. |
| Launcher uses `/branch` and reopens the branch | The copy kept the earlier context at 19001. |
| Project tries to select the other config directory | Both directions retained their own histories. |
| Stock CLI uses explicit OpenCCModels IDs | Parent, fork, nested fork, branch and conflict-derived IDs failed without a delivery. Forking the protected parent from the default profile failed too. |
| Stock CLI uses `--continue`, `--resume` or `--continue --fork-session` | Only the native control marker reached 19006, including when a newer conversation existed in OpenCCModels. |
| Stock `/resume` picker and `/resume <id>` | The named native row was visible. The protected ID was missing. A subsequent turn retained the native marker without the protected marker. |
| Unconfined stock CLI explicitly given the OpenCCModels directory | The alternative receiver obtained earlier synthetic context. This is a shared-profile control, outside the ordinary invocation guarantee. |

## Default profile preservation

The default fixture files were unchanged during setup, reinstall, ordinary OpenCCModels turns and the consented removal test. We then created a conversation through the original executable in its own profile. The test compared the files under `~/.claude` and `~/.claude.json` in the same disposable home.

- No change was observed during 15 seconds after the stock command exited.
- After another OpenCCModels resume and a three-second observation window, `~/.claude/daemon.json` appeared with two bytes. All other observed files were byte-identical, including settings and history. A shorter control run also observed this change.
- The snapshots do not identify the writer. We did not remove the file, edit the original profile to compensate, or treat the difference as harmless. **Full profile preservation remains unverified.** Inspect `stock_byte_preservation` independently of the routing checks.

## Derived sessions remain unsafe under a model conflict

[Claude Code creates a new session ID when it branches](https://code.claude.com/docs/en/sessions). We set the project's `ANTHROPIC_MODEL` to the native model before resuming the CheaperInference parent. Two normal operations reproduced a transfer without a picker change.

1. `--resume <parent> --fork-session` sent the previous marker to 19000.
2. Opening the parent with `--resume <parent>`, running `/branch` and submitting a normal message also sent that marker to 19000.

The gateway received the traffic at the correct local endpoint. Its existing first-request rule accepted the new ID. The profile separates histories across launches but does not pass the parent's provider authorization to children. Specifying the original exact model on a control fork kept it on 19001. That observation does not protect the in-process branch path. This failure does not require an attacker, a modified binary or deliberate circumvention.

**Release criterion.** A child carrying earlier context must retain the parent's provider or stop before dispatch unless a provider change is explicitly authorized. This evaluation leaves the gateway untouched. The profile test reports `profile_isolation` separately from `fork_inherits_binding`, `branch_inherits_binding` and `release_gate`. An exit code of zero confirms completion of the profile regression, including its negative control.

## Threat boundary

The directory is visible to child processes. An unconfined program under the same account can choose it or read files directly. The supported agent profile uses sandbox filesystem rules and Claude Code tool permissions for both directories. In the Bash test the tool could write a report in the project. It could not access either settings file, read the gateway identity, change routing or reach the listener. The original profile has its own policies. OpenCCModels does not impose its sandbox on a separate stock installation or protect unconfined integrations.

We also evaluated the optional [subprocess environment scrub](https://code.claude.com/docs/en/env-vars#what-the-subprocess-environment-scrub-removes). In the pinned guest enabling it made the project read-only to the Bash test, even with an explicit project write allowance. The launcher leaves the user's scrub setting alone. Hiding a path would not provide process isolation.

## Reproduce

Run on a clean TermSquad snapshot with synthetic fixtures only.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh profiles
termsquad sandbox run --artifact export -- bash qa/run.sh main
termsquad sandbox run --artifact export -- bash qa/run.sh retirement
```

- [Profile comparisons](profiles.json) from `89f93a04-7676-4d5a-84b9-35477be67b9c`.
- [Consented retirement](retirement.json) from `4ce6d806-8270-44d5-a4eb-66b792e7fcc8`.
- [Agent, routing and UI regressions](main.json) from `e0c476ec-643c-4a5b-bbdc-fec0ac7c4796`.
- [Test source](../../../qa/profiles.py) and [previous launcher evidence](../launcher/README.md). The older launcher and routing suites explicitly select the shared profile for their original bypass controls.
