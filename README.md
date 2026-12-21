# OpenCCModels

Your favorite models, in Claude Code.

**Feasibility experiment only — NO-GO for authenticated use.** The mod cannot enforce the routing boundary if the engine skips it. Never install this fixture or use it with credentials. The findings concern Claude Code 2.1.353 in an isolated mock environment.

- [Decision and next steps](docs/validation/feasibility-decision.md)
- [Security findings](docs/validation/security-assessment.md)
- [Sandbox checks](docs/validation/sandbox-isolation.md)
- [Mock results](docs/validation/mock-spike-results.md)
- [Design](docs/superpowers/specs/openccmodels-design.md) and [plan](docs/superpowers/plans/technical-feasibility-spike.md)

## Reproduce in a disposable TermSquad Remote Sandbox

Review the snapshot first. Run from this repository with no environment forwarding. Never invoke the shell script directly on the coordinating machine.

```sh
termsquad sandbox quota
termsquad sandbox run --max-minutes 8 --artifact export -- bash tests/run.sh
```

The job requires a fresh Linux environment with Node, npm, Python 3, iproute2 and user network namespaces. It installs the pinned CLI in a temporary prefix. Every CLI invocation and both HTTP endpoints then run inside a separate namespace with loopback only. No signing in, paid inference, real provider credentials, production configuration or external services are needed during the tests.

The runner returns exit 1 if any required assertion fails. This is expected for the recorded build. Inspect the returned `export/results.json` and the cleanup receipt. An installation or infrastructure failure alone is not a reproduction. The decisive evidence is a Messages request with the external identifier at mock A. The fixture never contacts a real inference service.

TermSquad automatically requests cleanup. If the job state is uncertain, check `termsquad sandbox list` and stop the specific outstanding job with `termsquad sandbox stop JOB_ID`. Never rerun an ambiguous job or switch to local execution. Keep the report free of keys, transcripts, headers, raw traffic and user configuration.

## License

[MIT](LICENSE)
