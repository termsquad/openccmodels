# Technical feasibility spike

See the [approved design](../specs/openccmodels-design.md). Only phases 0 and 1 are authorized. Do not publish, use real credentials or run Claude Code on the coordinating VM.

## Phase 0 — TermSquad Remote Sandbox

1. Verify quota, filtered snapshot, independent home, source recovery, official installation and cleanup. Return only reviewed artifacts.
2. Check for private interactive human input and verify confidentiality with dummy data before considering a real login. A synthetic PTY is insufficient. Report a blocker if unavailable and continue only with mocks.
3. Install Claude Code 2.1.353 from the official npm package in a temporary prefix. Isolate all Claude processes and mocks in a loopback-only network namespace. Use a fresh project, synthetic API markers and no inherited credentials.

## Phase 1 — Evidence required

1. Validate a minimal mod, generate build-specific types, run a local diagnostic command and inspect native picker options before and after injection. Check selection and persistence.
2. Observe two independent HTTP destinations. Test native pass-through and exact external mapping, authentication isolation, counting and auxiliary calls, streaming, tools and results, cancellation, multi-turn continuity and provider errors.
3. Inject exceptions, timeout, invalid responses, failed error handling, missing credentials, disconnection, invalid IDs and redirects. Check disabled, missing, failed and reloaded plugins, saved defaults, resume and organizational controls. Distinguish actual experiments from untested cases.
4. Any unintended dispatch fails the design. Stop the routing approach on a definitive counterexample. Absence of evidence never counts as a pass. Preserve sanitized source, results and limitations. Verify cleanup and compare main installation metadata.

## Decision and deferred work

Report GO only with all mandatory mock guarantees demonstrated. Otherwise report NO-GO for a counterexample or BLOCKED for missing evidence. Only after GO, private login verification and explicit authorization of a dedicated key and budget, test native Claude → discovered DeepSeek via CheaperInference → native Claude. Verify coding tools, context recall, billing and subscription continuity. Stop for review before further work.
