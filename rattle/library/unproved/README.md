# Libraries for programs with no verdict

These crates stand for packages of others that `antt/` uses, so that it can be built with Rattle (#2077). Nothing here is proved, and a program that uses one can only be built with `--unproved`.

- `libc` has the names of the C library that `antt/` calls, over Linux's system calls. No C library is linked. It is for x86-64 only.

A crate here that declares a system call is named in `--library-crates`. [`tests/unproved/libc.sh`](../../tests/unproved/libc.sh) builds and runs `libc`.
