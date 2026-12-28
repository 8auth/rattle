## What this changes

Scroll a part of the page in `ui-terminal`: an element with a fixed height and a non-visible `overflow` now clips its content and scrolls it, and the part holding the focus or under the pointer is the one that scrolls. Nested scrolling parts are supported. Fixes #1799.

## How it was checked

- `stack/test.sh ui-terminal` via the GitHub runner (`check-branch.yml`, run 52340644958) passed.
- Added tests for a scrolling part showing its focus and a part inside a part.

## What I could not check

- I could not build or run the Rust tests locally on this macOS arm64 machine (no Docker for `stack/in-linux.sh`); the runner check above covers them.

## Checklist

- [x] My checks are green: `tools/check.py --before-ci` passed at `bd7e1b51d2b8` (merged with main at `b0ae6fb9dcae`; CI runs the tests)
- [x] I can explain every line of this PR.
- [x] I may send this under Apache 2.0 (see CONTRIBUTING.yaml, inbound = outbound).
- [x] Tests or proofs cover the change.

## LLM use

- [x] An LLM helped. Model(s): OpenCode (Beam Contributor max) and what it did: code / tests.
- [x] Agent: OpenCode (Beam Contributor max) declares that the checks passed on what it submits.

Fixes #1799