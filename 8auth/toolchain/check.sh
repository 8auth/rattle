#!/bin/bash
set -euo pipefail

image=$1
work=$2
cd "$work"
mkdir whole
crane export "$image" - | tar -xf - -C whole --no-same-owner --exclude='dev/*'
echo "== nothing private inside $image"
found=0
look() {
  if [ -n "$2" ]; then
    echo "FOUND $1:"
    echo "$2" | head -20
    found=1
  else
    echo "none: $1"
  fi
}
look "files that the image adds in a home folder" "$(cat layer.files rust-layer.files bazel-layer.files | grep -E '^(home|root)/' || true)"
look "keys, tokens and credentials by name" "$(find whole \( -name 'id_rsa*' -o -name 'id_ed25519*' -o -name '.netrc' -o -name '.git-credentials' -o -name 'config.json' -path '*/.docker/*' -o -name '*.key' -o -name '.npmrc' -o -name '.pypirc' \) -print 2>/dev/null)"
look "private keys in text" "$(grep -rlIE 'BEGIN (RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY' whole 2>/dev/null | grep -v '/usr/share/doc/\|/usr/lib/python3' || true)"
look "GitHub tokens" "$(grep -rlaE 'gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60,}' whole 2>/dev/null || true)"
if [ -n "${PRIVATE_PATTERNS:-}" ]; then
  look "what PRIVATE_PATTERNS names" "$(grep -rlaE "$PRIVATE_PATTERNS" whole 2>/dev/null || true)"
fi
look "the depot's runner" "$(find whole -name 'depot-runner' 2>/dev/null)"
look "the old compiler" "$(find whole -path '*/opt/rattle*' 2>/dev/null | head -3)"
look "environment beyond the expected" "$(crane config "$image" | python3 -c 'import json,sys; [print(e) for e in json.load(sys.stdin)["config"].get("Env",[]) if e.split("=")[0] not in ("PATH","USE_BAZEL_VERSION","BAZELISK_HOME")]')"
echo "== what the image adds to Debian, by folder"
for f in layer rust-layer bazel-layer; do echo "$f: $(wc -l < $f.files) files"; cut -d/ -f1-3 $f.files | sort | uniq -c | sort -rn | head -12; done
echo "== tools in the image"
for program in rustc cargo; do "whole/opt/rust/bin/$program" --version; done
sha256sum whole/usr/local/bin/bazelisk $(find whole/opt/bazelisk -type f -name 'bazel*' -perm -u+x)
[ $found = 0 ] && echo "nothing private found" || { echo "something private found"; exit 1; }
