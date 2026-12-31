#!/usr/bin/env python3
# Copyright 2026 8auth
# SPDX-License-Identifier: Apache-2.0

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import programs


def openssl(folder, *args):
    subprocess.run(["openssl", *args], cwd=folder, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        openssl(work, "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "key.pem")
        openssl(work, "req", "-x509", "-new", "-key", "key.pem", "-out", "chain.pem", "-days", "2", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost")
        tool = programs.build(work / "out", ["http", "server", "tls", "https"], {"slow_record": HERE / "slow_record.rt"})["slow_record"]
        run = subprocess.run([str(tool), str(work / "chain.pem"), str(work / "key.pem")], timeout=180)
        sys.exit(run.returncode)


if __name__ == "__main__":
    main()
