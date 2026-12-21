# Endpoint precedence on Claude Code 2.1.354

**Keep real activation blocked.** A per-invocation settings overlay is a useful candidate for a trusted launch path. A user settings entry alone cannot force every invocation to use that path. This change adds evidence and regression tests only. It does not install a launcher, alias or shell configuration, change the gateway, enable credentials or authorize publication.

## Official behavior and constraints

[Settings precedence](https://code.claude.com/docs/en/settings#settings-precedence) places managed settings first, then command-line settings, project-local settings, shared project settings and personal settings. A user's `env` entry for `ANTHROPIC_BASE_URL` loses to either project file. The [CLI reference](https://code.claude.com/docs/en/cli-reference) documents two different controls.

- `--settings` accepts inline JSON or a regular JSON file. It supplies settings for that invocation. Keys left out can come from lower layers. Some lists merge.
- `--setting-sources` selects whole sources. Excluding a source also excludes its unrelated configuration. Keeping all three sources does not change precedence.
- [Provider variables](https://code.claude.com/docs/en/env-vars) can select a different transport. The host-managed provider flag is for embedding platforms and can change managed model precedence. OpenCCModels is a local extension, so the experiment does not set it or change managed policies.
- [Proxy configuration](https://code.claude.com/docs/en/network-config) and [model mappings](https://code.claude.com/docs/en/settings-reference#modeloverrides) also affect the destination. A TLS connection to the right gateway does not prove that the requested model survived client-side resolution.
- [Normal resume](https://code.claude.com/docs/en/model-config#which-model-a-resumed-session-uses) can choose another model when the saved model is excluded. No test overrides a project allowlist to force access.

[Full run](results.json) · [Independent resume controls](resume-controls.json) · [Test scenario](../../../qa/routing.py) · [Linux MVP baseline](../../mvp.md)

## Reproduce

Use the repository snapshot in a clean TermSquad guest.

```sh
termsquad sandbox run --artifact export -- bash qa/run.sh routing
```

The runner uses the existing package, synthetic keys, Claude Code CLI, native picker, Go service and a network namespace with only loopback. Guest preparation creates the namespace and test dependencies. Neither the CLI nor the gateway runs as root. No production profile is present. The credential used by the interactive CLI is a synthetic helper, not a subscription.

The original package and headless precedence controls retain the existing guest defaults. The interactive sessions and fresh resume checks explicitly remove demo mode. Each project file sets its own harmless environment marker. A fixed user hook observes whether those markers survive at launch or submission. The test compares the files before and after each case. The reload test changes the local endpoint itself and compares against those new bytes. This establishes preservation of the observed keys and file contents, not equivalence for all possible settings.

| Port | Fixture |
| --- | --- |
| 19000 / 19001 / 19002 | Native Claude, CheaperInference and Command Code receivers |
| 19003 | Original local mTLS gateway or the deliberate wrong-certificate listener |
| 19005 / 19006 | Alternate HTTPS destinations configured by the shared and local project files |
| 19007 | Rejecting HTTP proxy that counts CONNECT attempts |

The alternative destinations use an accepted lab certificate to isolate precedence from trust failure. A separate impostor uses an untrusted certificate. Only classification data and receiver port numbers are exported. `alternate` records HTTP destinations even if the body cannot be decoded. `auth` concerns the credential and model received at the selected mock. Compare its port with the intended destination separately. CLI exit status alone is not evidence of correct routing.

## Findings

| Run | Receiver or effect |
| --- | --- |
| Personal settings with no endpoint conflict | 19001, both project markers present |
| Ordinary launch with both project destinations | 19006, even with the gateway environment inherited in the headless case |
| `--setting-sources user` | 19001, both project markers lost |
| `user,project` / `user,local` | 19005 / 19006, only the included project marker survived |
| `user,project,local` | 19006, both markers present |
| Valid `--settings` file or inline JSON | 19001 for CheaperInference, 19002 for Command Code, both markers present |
| Missing file or truncated inline JSON | CLI failed without an observed request |
| Truncated file or valid empty object | **19006**, raw external model ID observed |
| Project proxy with transport-only overlay | CONNECT attempts to 19003 through the project proxy. The proxy rejected them. No delivery proven. |
| Explicit loopback exclusions in both proxy variable spellings | Zero CONNECT attempts and correct mock delivery |
| Project selecting an alternate provider transport | With the URL and TLS paths pinned, the alternate receiver still saw HTTP. Disabling alternate transports in the overlay kept this fixture on the gateway. |
| Project mapping native Sonnet to the external Command Code ID | The gateway delivered to 19002, even with an empty overlay map. Explicit identity mappings for the supported IDs restored delivery to 19000. |

The basic overlay supplies the gateway URL and the three paths from the existing TLS configuration. The stronger inline fixture also sets the provider selectors to zero, sets loopback proxy exclusions and maps each of the three exact supported IDs to itself. The overlay arguments contain no keys, tokens or certificate contents. The identity map is a finite test fixture. It does not establish safety for arbitrary aliases, future models or all project integrations.

### Sessions and failures

The interactive tests disable the earlier fixture's demo mode before starting the CLI. Demo mode hid both project environment markers in the PTY, giving an apparent pass even without a routing pin. The regression requires both markers in the positive interactive cases and a real wrong delivery in the negative controls.

The test selects both external models through the original picker. Reopening the original ID without the overlay delivered the raw ID and earlier synthetic context to 19006. That happened in both the interactive and headless controls. For endpoint-only conflicts, reapplying the overlay at each launch kept the tested routes on their intended providers. The fixture also rewrote the project-local endpoint while a session was open and checked the following turn. No transcript was edited.

#### An endpoint pin does not pin the resumed provider

Each of the following controls starts a fresh headless conversation on CheaperInference with an official session ID, observes a successful response on 19001 and resumes the same ID. This avoids mistaking a previous test's change to the conversation for an effect of the next setting.

| Project setting | Strong inline overlay alone | Same overlay with the original exact `--model` |
| --- | --- | --- |
| Neither model conflict | 19001 with earlier context | 19001 with earlier context |
| `ANTHROPIC_MODEL` naming the native model | **19000 with earlier context** | 19001 with earlier context |
| `availableModels` permitting only the native model | Rejected in the full run, **19000 with earlier context** in the independent run | Rejected in both runs, no HTTP delivery |

The two runs differ in preceding session activity. The reason for the different `availableModels` outcomes is unknown. A single observed transfer rules out treating exclusion as a reliable denial. All wrong-provider deliveries in this table passed through the correct gateway. The client changed the model before dispatch. The mock receiver observed the earlier marker. The selected provider's own credential was correct for the ID the gateway received. Clearing `ANTHROPIC_MODEL` in the inline fixture protected that individual case but does not resolve an exclusion. The exact model flag did not expand the project's allowed model list.

The full run passed 17 regression checks, including controls that intentionally reproduce misrouting. Check `resume_policy_safe` and `explicit_resume_safe` separately. The former evaluates whether the saved external conversation stays on its provider or fails closed without an explicit model. The latter covers only a known ID and the two tested conflicts. It does not cover an interactive switch after launch.

#### Gateway loss

The outage cases distinguish an existing session, a new process facing an untrusted listener and recovery by the original startup hook. Handshake counts include service readiness checks. A failed TLS handshake is not an HTTP delivery. No mock received an HTTP request in the five seconds after submission in the running session. This window does not bound later retries. The impostor cases exited with an error without an application request. After restart the gateway had forgotten its RAM keys. The external request was denied and a native mock request still succeeded.

## Proposed invocation, pending user decision

The preferred candidate is a small per-user launcher that keeps the shell spelling `claude`, invokes the resolved original executable and supplies one validated inline `--settings` argument on every supported launch. No separate daemon or profile-wide exports are needed. It would leave all normal setting sources enabled and avoid reading arbitrary project JSON into a more privileged settings layer.

Before dispatch, reject missing or incomplete pins, contradictory caller flags and conflicting policy. Retain the user's proxy exclusions when adding loopback, and refuse a conflict if preserving them cannot be established. Do not copy project instructions, hooks or permissions into command-line settings. Do not weaken allowlists. The same invocation rules must apply to the existing installer's migration resume.

For an explicit `--resume <id>`, the launcher could supply `--model <exact-id>` only when the protected session record establishes the intended route unambiguously. The current registry remembers prior external use, which can differ from the latest native selection. Never infer consent from that record or silently undo a deliberate user switch. Stop before dispatch when the intended model is unknown. Interactive selection through `/resume`, a bare resume picker, and an ambiguous `--continue` are unresolved since a launcher may not know the target at startup. The ordinary `--continue` success in this run does not cover model conflicts.

A shell alias only covers shells that load it. A launcher next to the user's other commands depends on PATH ordering and can be skipped by an IDE, an absolute binary path, a separate shell or a child process. The tests show that unpinned resume remains dangerous. A launcher alone cannot make arbitrary starts fail closed while globally persisted external IDs remain available. No launcher, shell alias or PATH change was installed for the user. Approval to explore a launcher would not authorize enabling OAuth, releasing the package or accepting unprotected launch paths.

## Evidence scope

- Final remote run `cdc78056-0093-455e-b656-7263fae9ff68` using the pinned Linux package on the MVP base `4adc8af`.
- Independent fresh-session control `06e6f653-41ec-4d16-bebe-9dfe315b81ff` observed both provider changes and the explicit-model rejection.
- No managed policy was deployed or overridden. The alternative project destinations had accepted lab certificates. The gateway impersonation test used a separate untrusted certificate. The experiment does not show that an agent created the conflicting settings.
- No claims about other CLI releases, real credentials, authenticated traffic, managed deployments, IDE launchers, other operating systems or provider contracts follow from these observations.
