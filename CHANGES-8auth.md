# Changes in this branch

This branch is Open Rattle at commit `478517b9c1a8219955c389452842dcefbdcd0806`, which their tag `v0.20.0-rc.1` names, plus the commits listed here. 8auth builds its compiler from this branch. Each change of ours is listed with what it does and why, as section 4(b) of the Apache License 2.0 asks.

| Change | What | Why |
|---|---|---|
| List the changes of the 8auth branch in CHANGES-8auth.md | adds this file | so the changes of this branch can be read in one place |
| Test that one slowly sent TLS record can't outlast the request deadline | adds `stack/https/slow_record.rt` and `stack/https/slow_record.py`, a program built on `https` with the Rattle compiler and its driver | it shows the fault of GHSA-98rq-5xvq-53jw on this tree: a request sent one byte each 40 ms in one record was answered after 27 s, past the server's 10 s deadline |
| Make the socket's read timeout the most one TLS read waits in all | `TlsStream::read` in `stack/https/src/lib.rt` takes the socket's read timeout as a deadline for the whole read and puts the timeout back after each wait | so a client can't hold a request past its deadline by sending a record slowly. The test above is cut off at 10 s with no answer |
| Build the toolchain image with Bazelisk | adds `8auth/toolchain/build.sh` and `check.sh`: Debian 12 by digest, its packages, Rust nightly 2026-08-15 and Bazelisk 1.31.0 with Bazel 9.3.1, each checked against its SHA-256, a Bazel repository cache of what the standard library, its proofs and the formatter fetch, which the recipe shows is enough with the network cut off, and a check that the image holds no keys, tokens or home files of ours | so the standard library, its proofs and the formatter build with the Bazel and Rust that this tree names, with no network, in an image anyone can rebuild |
| Test that the compiler refuses a NAME=PATH word with a second = | adds `rattle/compiler/cli/tests/second_equals.sh`, which builds one crate from a plain folder and from a folder named `with=equals` | it shows the fault of GHSA-8fh8-g3fx-84rx on this tree: the compiler of 478517b9c1 builds both |
| Refuse a NAME=PATH word with a second = | `name_and_path` in `rattle/compiler/cli/src/arguments.rt` refuses such a word | every step that takes `NAME=PATH` reads it there, so a file or folder with an `=` can't make a step read another file than the one shown, whether the word comes from a direct call or from the Bazel rules |

GHSA-4252-v83w-4w32 (a tag check and the P-256 table lookup that take a time that depends on secrets) is about builds made with rustc. Here only the Rattle compiler builds `stack/`. I read the machine code that it makes for `crypto::ct::eq` and `Point::lookup` at the level `stack/rattle.sh` builds with and at `-O3`: `eq` runs over every byte and branches only on the lengths and its loop index, and the lookup reads all 16 entries and keeps one by a mask, with no branch on the index. So this branch has no change for it.

