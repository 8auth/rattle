# Changes in this fork

This is 8auth's fork of [Rattle](https://github.com/anthropics/rattle). It isn't affiliated with or endorsed by the original authors. It starts at their commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, and every commit of ours is listed here with its reason. A file that we change says so at its top. Everything that isn't listed is theirs, unchanged.

## Fetch each crate for the notices with antt's lock file

`rattle/bootstrap/notices.sh` copies the license of every crate that is linked into the compiler. It asked Cargo for each crate without a lock file, and Cargo doesn't pick a version that was withdrawn from crates.io unless a lock file names it. `serde_core` 1.0.229, which antt locks, was withdrawn on 2026-12-08, so the script stopped. It now gives Cargo `antt/Cargo.lock`, as the build does. The compiler doesn't change.
