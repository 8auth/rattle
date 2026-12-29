#!/usr/bin/env bash
# Copyright 2026 Open Rattle contributors
# SPDX-License-Identifier: Apache-2.0

set -euo pipefail

bin="$1"
input="$2"
expected="$3"

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

"$bin" "$input" max2_mir "$tmp"
diff -u "$expected" "$tmp"
