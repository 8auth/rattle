#!/bin/bash
set -euo pipefail

target=$1
tag=$2
runner=$3
base=docker.io/library/debian@sha256:89752e4ca018819124905ecbc6990f385c0e2aab3b7cf7ccb104d7ad3fc5ab5b
nightly=2026-08-15
bazel_version=9.3.1
bazel_sha=7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c
bazelisk_version=v1.31.0
bazelisk_sha=37c6c243a5a0d2cb6a16a74012c108c47ae9eb5c0455251881e66e7f393a4ce1
packages=(bash ca-certificates curl file g++ gcc git libc6-dev make musl-tools patch python3 unzip xz-utils zip zstd)
here=$(cd "$(dirname "$0")" && pwd)
tree=$(cd "$here/../.." && pwd)
fetched=(//tools/format/cli:rattle_format //bazel:checked_logic //bazel:checked_linux_logic //library/core //library/os //library/access //library/heap //library/global //library/alloc //library/std)
work=$(mktemp -d)
cd "$work"
mkdir tools base layer state cache rust-parts rust-layer bazel-layer runner-layer cache-layer

curl -fsSL --retry 5 -o crane.tar.gz https://github.com/google/go-containerregistry/releases/download/v0.22.1/go-containerregistry_Linux_x86_64.tar.gz
echo "0ab7a1d6932a213aed964ce97666c3077fe691c8606413674a8b3e0b9ec4cda0  crane.tar.gz" | sha256sum -c -
tar -xzf crane.tar.gz -C tools crane
export PATH=$work/tools:$PATH
crane export "$base" - | tar -xf - -C base --no-same-owner --exclude='dev/*' var/lib/dpkg etc usr/share/keyrings

mkdir -p state/lists/partial cache/archives/partial
apt=(-o "Dir::State=$work/state" -o "Dir::State::status=$work/base/var/lib/dpkg/status" -o "Dir::Cache=$work/cache" -o "Dir::Etc=$work/base/etc/apt" -o Debug::NoLocking=1 -o APT::Sandbox::User= -o APT::Install-Recommends=0)
apt-get "${apt[@]}" -qq update
apt-get "${apt[@]}" -qq -y --download-only install "${packages[@]}"
mkdir -p layer/var/lib/dpkg/info
cp base/var/lib/dpkg/status layer/var/lib/dpkg/status
for deb in cache/archives/*.deb; do
  name=$(dpkg-deb -f "$deb" Package)
  echo "$name $(dpkg-deb -f "$deb" Version) $(sha256sum "$deb" | cut -d' ' -f1)" >> added
  dpkg-deb -x "$deb" layer
  dpkg-deb --fsys-tarfile "$deb" | tar -tf - | sed 's,^\.,,; s,/$,,; s,^$,/.,' > "layer/var/lib/dpkg/info/$name.list"
  { echo; dpkg-deb -f "$deb" | sed '1a Status: install ok installed'; } >> layer/var/lib/dpkg/status
done
for folder in bin sbin lib lib64; do
  [ -d "layer/$folder" ] || continue
  mkdir -p "layer/usr/$folder"
  cp -a "layer/$folder/." "layer/usr/$folder/"
  rm -rf "${work:?}/layer/$folder"
done
[ -e layer/usr/bin/cc ] || ln -s gcc layer/usr/bin/cc
mkdir -p layer/etc
cp base/etc/passwd base/etc/group layer/etc/
echo 'build:x:10001:10001::/home/build:/bin/bash' >> layer/etc/passwd
echo 'build:x:10001:' >> layer/etc/group
echo "== packages"
sort added

while read -r hash part; do
  curl -fsSL --retry 5 -o "rust-parts/$part.tar.gz" "https://static.rust-lang.org/dist/$nightly/$part.tar.gz"
  echo "$hash  rust-parts/$part.tar.gz" | sha256sum -c -
  tar -xzf "rust-parts/$part.tar.gz" -C rust-parts
  bash "rust-parts/$part/install.sh" --prefix=/opt/rust --destdir="$work/rust-layer" --disable-ldconfig > /dev/null
done <<PARTS
c55dd47911d44fb0f14f4aafcbfed83489e6bb5ca3849adc9a1a8d6cadb2dca0 rustc-nightly-x86_64-unknown-linux-gnu
a00f701da31271c4fd1e1f1beb4a5b1fce24d734a7533cefacb347772ccfcf40 cargo-nightly-x86_64-unknown-linux-gnu
a35feec0624e680018e80408fd5dede4d434ba871b436cfe7a23dd6c7e36fbd0 rust-std-nightly-x86_64-unknown-linux-gnu
db871c34163ee342e34bafc725cd19fe8a081d7a6cc553dd1e3a1ada5e9d83a5 rust-std-nightly-x86_64-unknown-linux-musl
6030fa0c01ab0f6eb45d3be500f1568cb7a59e22b4224421200a5768e2a9220d clippy-nightly-x86_64-unknown-linux-gnu
1a8b006754f0966fe3c7a7173f5a2ba599bf2886f3cf9110a4faf2c74302aa9f rustfmt-nightly-x86_64-unknown-linux-gnu
PARTS
rm -f rust-layer/opt/rust/lib/rustlib/install.log rust-layer/opt/rust/lib/rustlib/uninstall.sh
for program in rustc cargo cargo-clippy rustfmt; do "rust-layer/opt/rust/bin/$program" --version; done

mkdir -p bazel-layer/usr/local/bin bazel-layer/opt/bazelisk
curl -fsSL --retry 5 -o bazel-layer/usr/local/bin/bazelisk "https://github.com/bazelbuild/bazelisk/releases/download/$bazelisk_version/bazelisk-linux-amd64"
echo "$bazelisk_sha  bazel-layer/usr/local/bin/bazelisk" | sha256sum -c -
chmod 755 bazel-layer/usr/local/bin/bazelisk
ln -s bazelisk bazel-layer/usr/local/bin/bazel
BAZELISK_HOME=$work/bazel-layer/opt/bazelisk USE_BAZEL_VERSION=$bazel_version BAZELISK_VERIFY_SHA256=$bazel_sha \
  bazel-layer/usr/local/bin/bazelisk --output_user_root="$work/bazel-root" version
BAZELISK_HOME=$work/bazel-layer/opt/bazelisk USE_BAZEL_VERSION=$bazel_version BAZELISK_VERIFY_SHA256=$bazel_sha \
  bazel-layer/usr/local/bin/bazelisk --output_user_root="$work/bazel-root" shutdown
kept=$(find bazel-layer/opt/bazelisk -type f -name 'bazel*' -perm -u+x)
[ "$(echo "$kept" | wc -l)" = 1 ]
echo "$bazel_sha  $kept" | sha256sum -c -
chmod -R a+rX bazel-layer/opt/bazelisk

bazel_in_tree() {
  (cd "$tree/rattle" && BAZELISK_HOME=$work/bazel-layer/opt/bazelisk USE_BAZEL_VERSION=$bazel_version BAZELISK_VERIFY_SHA256=$bazel_sha \
    "$work/bazel-layer/usr/local/bin/bazelisk" --output_user_root="$work/$1" "${@:2}")
}
cached=$work/cache-layer/opt/bazel-repo-cache
mkdir -p "$cached" bazel-layer/etc
[ -e "$tree/rattle/build/rattle" ] || { mkdir -p "$tree/rattle/build"; : > "$tree/rattle/build/rattle"; chmod 755 "$tree/rattle/build/rattle"; }
echo "== fetch into the repository cache"
bazel_in_tree fetch-root fetch --lockfile_mode=error --repository_cache="$cached" --color=no --curses=no "${fetched[@]}"
bazel_in_tree fetch-root shutdown
echo "== the same targets with no network"
offline=(build --nobuild --lockfile_mode=error --repository_disable_download --repository_cache="$cached" --color=no --curses=no "${fetched[@]}")
if unshare -rn true 2>/dev/null; then
  echo "in a network namespace of its own, with the interfaces: $(unshare -rn ls /sys/class/net | tr '\n' ' ')"
  cut_off=(unshare -rn)
else
  echo "no network namespace here, so every proxy points at a closed port"
  cut_off=(env HTTPS_PROXY=http://127.0.0.1:9 HTTP_PROXY=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 http_proxy=http://127.0.0.1:9)
fi
(cd "$tree/rattle" && "${cut_off[@]}" env BAZELISK_HOME="$work/bazel-layer/opt/bazelisk" USE_BAZEL_VERSION=$bazel_version BAZELISK_VERIFY_SHA256=$bazel_sha \
  "$work/bazel-layer/usr/local/bin/bazelisk" --output_user_root="$work/offline-root" "${offline[@]}")
bazel_in_tree offline-root shutdown
echo "$(find "$cached" -type f | wc -l) files, $(du -sh "$cached" | cut -f1) in the repository cache"
echo 'common --repository_cache=/opt/bazel-repo-cache' > bazel-layer/etc/bazel.bazelrc

crane export "$runner" - | tar -xf - -C runner-layer --no-same-owner usr/local/bin/depot-runner

layer() {
  (cd "$1" && find . ! -type d | sed 's,^\./,,' | LC_ALL=C sort > "../$1.files" && tar --no-recursion --owner=0 --group=0 --numeric-owner --mtime=@0 -T "../$1.files" -cf "../$1.tar")
}
layer layer
layer rust-layer
layer bazel-layer
layer runner-layer
mkdir -p own/home/build
tar --owner=10001 --group=10001 --numeric-owner --mtime=@0 -C own -cf home.tar home
(cd cache-layer && find . | sed 's,^\./,,' | grep -v '^\.$' | LC_ALL=C sort > ../cache-layer.files && tar --no-recursion --owner=10001 --group=10001 --numeric-owner --mtime=@0 -T ../cache-layer.files -cf ../cache-layer.tar)

crane append -b "$base" -f layer.tar -f rust-layer.tar -f bazel-layer.tar -f cache-layer.tar -f home.tar -t "$target:$tag" > /dev/null
crane mutate "$target:$tag" --user 10001:10001 --workdir /home/build \
  --env PATH=/opt/rust/bin:/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin \
  --env USE_BAZEL_VERSION=$bazel_version --env BAZELISK_HOME=/opt/bazelisk \
  --label "org.opencontainers.image.title=openrattle-toolchain" --label "org.opencontainers.image.version=$tag" \
  --label "org.opencontainers.image.base.digest=${base#*@}" -t "$target:$tag" > /dev/null
crane append -b "$target:$tag" -f runner-layer.tar -t "$target:$tag-depot" > /dev/null
crane mutate "$target:$tag-depot" --cmd /usr/local/bin/depot-runner -t "$target:$tag-depot" > /dev/null

echo "== pushed"
echo "$target:$tag@$(crane digest "$target:$tag")"
echo "$target:$tag-depot@$(crane digest "$target:$tag-depot")"
crane config "$target:$tag" | python3 -c 'import json,sys; c=json.load(sys.stdin); print(json.dumps(c["config"], indent=1)); print(len(c["rootfs"]["diff_ids"]), "layers")'
crane manifest "$target:$tag" | python3 -c 'import json,sys; print(sum(l["size"] for l in json.load(sys.stdin)["layers"]), "bytes compressed")'
bash "$here/check.sh" "$target:$tag" "$work"
