# Copyright 2026 Open Rattle contributors
# SPDX-License-Identifier: Apache-2.0

"""Plant one fault at a time in copies of the model and the saved PTX."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


MODEL = Path(__file__).resolve().parents[1]
CODE = Path("antt/emitted/src/EmittedVectorAdd.antt")
REPLAY = "src/EmittedVectorAddProof/Solo.antt"
EXAMPLES = "src/EmittedVectorAddExamples.antt"
LEAN_CHECK = "PTXModel/EmittedVectorAddAnTT.lean"


def replace_once(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise RuntimeError(f"{path.name}: expected exactly one occurrence of {before!r}")
    path.write_text(text.replace(before, after))


def checked(label, command, directory, *, refusal=None, env=None):
    run = subprocess.run(
        command, cwd=directory, env=env, text=True, encoding="utf-8",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, timeout=600,
    )
    if refusal is None:
        if run.returncode:
            raise RuntimeError(f"{label}: clean check failed\n{run.stdout}")
        print(f"PASS {label}", flush=True)
    elif run.returncode == 1 and refusal in run.stdout:
        print(f"REFUSED {label}", flush=True)
        print(run.stdout.rstrip(), flush=True)
    else:
        raise RuntimeError(f"{label}: expected a refusal about {refusal!r}\n{run.stdout}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("antt", type=Path, help="AnTT checker")
    parser.add_argument("--antt-only", action="store_true")
    options = parser.parse_args()
    checker = str(options.antt.resolve())
    ant_check = [checker, "check", "--no-cache"]
    controls = [
        (
            "block plus lane",
            CODE,
            "add32 5 3 4,",
            "add32 5 1 4,",
            REPLAY,
            "initial-replay",
        ),
        (
            "store into an input",
            CODE,
            "stF32 22 2,",
            "stF32 12 2,",
            REPLAY,
            "initial-replay",
        ),
        (
            "drop the bounds branch",
            CODE,
            "braUnless 0 44,",
            "braUnless 0 22,",
            REPLAY,
            "initial-replay",
        ),
        (
            "drop the 32-bit addition wrap",
            Path("antt/emitted/src/Emitted.antt"),
            "r = set s.r d (word32 (s.r a + s.r b))",
            "r = set s.r d (s.r a + s.r b)",
            EXAMPLES,
            "wraps-at-add",
        ),
    ]
    for module in (REPLAY, EXAMPLES, "src/EmittedVectorAddProof.antt"):
        checked(module, [*ant_check, module], MODEL / "antt/emitted")

    with tempfile.TemporaryDirectory(prefix="emitted-controls-") as directory:
        root = Path(directory)
        copied = root / "ptx-model"
        (root / "antt").symlink_to(MODEL.parent / "antt", target_is_directory=True)
        shutil.copytree(MODEL, copied, ignore=shutil.ignore_patterns(".lake", ".antt-cache", "__pycache__"))
        for label, file, before, after, module, refusal in controls:
            path = copied / file
            original = path.read_bytes()
            try:
                replace_once(path, before, after)
                checked(label, [*ant_check, module], copied / "antt/emitted", refusal=refusal)
            finally:
                path.write_bytes(original)

        if not options.antt_only:
            # lake builds the clean imports. Running lean on the copy recompiles
            # the guard while reusing those imports, including when the PTX differs.
            subprocess.run(["lake", "build"], cwd=MODEL, check=True, timeout=900)
            env = dict(os.environ)
            env["LEAN_PATH"] = os.pathsep.join(
                path for path in (str(MODEL / ".lake/build/lib/lean"), env.get("LEAN_PATH")) if path
            )
            lean = ["lean", LEAN_CHECK]
            checked("saved PTX and AnTT list", lean, copied, env=env)
            replace_once(copied / "emitted/vector_add.ptx", "add.u32 %r5, %r3, %r4;", "add.u32 %r5, %r1, %r4;")
            checked("saved PTX opcode only", lean, copied, refusal='decide (read ptxSource "vector_add" = some code)', env=env)


if __name__ == "__main__":
    main()
