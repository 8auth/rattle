#!/bin/sh
# Copyright 2026 8auth
# SPDX-License-Identifier: Apache-2.0

set -u
rattle=$1
std=$2
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
libraries=core,os,access,heap,global,alloc,std
words=
for library in $(echo $libraries | tr , ' '); do
  words="$words $library=$std/$library.rti"
done

build() {
  folder=$1
  mkdir -p "$work/$folder"
  printf 'fn main() {}\n' > "$work/$folder/main.rt"
  "$rattle" build --unproved --crate-name app --output "$work/$folder/app" --library-crates $libraries $words "app=$work/$folder/main.rt,core,std" > "$work/$folder/said" 2>&1
}

if ! build plain || [ ! -x "$work/plain/app" ]; then
  echo "a crate in a plain folder does not build, so this test says nothing:"
  cat "$work/plain/said"
  exit 2
fi
if build "with=equals" || [ -e "$work/with=equals/app" ]; then
  echo "the compiler took a NAME=PATH word with a second ="
  exit 1
fi
cat "$work/with=equals/said"
echo "the compiler refused a NAME=PATH word with a second ="
