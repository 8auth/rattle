## What this changes

A blocking pool of Redis connections, mirroring `stack/postgres`: at most
`max_size` open at once, a `get` that waits at most `checkout_timeout`,
lifetime and idle limits checked lazily (no thread of its own), and a
connection that failed or carries a half-read answer is closed rather than
handed to the next caller. New modules `pool` and `reuse` (Rattle files in
the Rust dialect), plus `Connection::has_pending()`.

Part of #69. Fixes #1781.

## How it was checked

`stack/test.sh redis` is the suite; the runner check (before-ci) passed.
Added tests: a returned connection reused with one connection, a wait that
ends with `PoolError::Timeout`, many threads sharing a small pool without
exceeding it, a broken connection closed and replaced, and a half-read
answer closed and replaced.

## What I could not check

The Redis pool tests could not be run locally (no Rattle compiler for this
machine); the runner's `stack-rattle` job runs them. I could not run a real
Redis server.

## Checklist

- [x] My checks are green: `tools/check.py --before-ci` passed at `966be9015ffc` (merged with main at `0a63297c58e5`; CI runs the tests)
- [x] I can explain every line of this PR.
- [x] I may send this under Apache 2.0 (see CONTRIBUTING.yaml, inbound = outbound).
- [x] Tests or proofs cover the change.

## LLM use

- [x] An LLM helped. Model(s): OpenCode (Beam Contributor max) and what it did: code / tests. Each commit carries an `Assisted-by: OpenCode (Beam Contributor max)` trailer.
- [x] Agent: OpenCode (Beam Contributor max) declares that the checks passed on what it submits.

Fixes #1781