# Switchboard engineering guidelines

## Development
- Prefer the simplest solution that satisfies the agreed requirements.
- Reuse existing code; extract shared code only for real duplication.
- No speculative features, hypothetical edge cases or unnecessary abstractions.
- For major changes: brief → architecture review → implementation → self-review → acceptance → independent review.
- Keep changes within the agreed scope; do not silently change architecture or contracts.

## Documentation
- Write for humans and agents using the same concise documents.
- Prefer short bullet lists of decisions, rules, requirements and commands.
- One rule per bullet; no filler, repetition or long narrative.
- Keep one authoritative source per topic; link instead of duplicating.
- Record actual behavior, limitations and verified results; remove obsolete text.

## Testing
- Run relevant unit tests and builds for code changes.
- Exercise business logic and security through real HTTP/MCP APIs; do not require a browser for backend integration.
- Keep frontend tests/build separate; trigger them on UI or UI-facing API changes, and allow explicit acceptance runs.
- Test frontend as an API client; do not duplicate backend business-logic coverage.
- Give each major feature its own automated integration suite.
- Run the relevant feature suite during implementation; do not run the entire regression suite for every change.
- Run full acceptance/regression before final review and merge, including applicable new feature suites.
- Prefer real, deterministic end-to-end fixtures; automate installation, lifecycle, recovery and cleanup.
- Keep external-service compatibility checks separate from deterministic regression tests.
- Dedicated test VMs are disposable: reset Docker resources automatically, retain images/build cache, never reset production.
- Run manual experiments only after stopping the dedicated runner and finishing active jobs.
- Keep public or untrusted PRs off private home runners.

## Review
- Check requirements, regressions, simplicity, duplication and test evidence.
- Separate confirmed defects from optional improvements.
- Report blockers and untested behavior; never claim an unverified pass.
- Do not merge or deploy without the agreed approval.
