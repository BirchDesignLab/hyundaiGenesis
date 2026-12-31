#!/bin/bash
# Explicit download step for the Ubuntu 22.04 amd64 lab. Never run as root.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
if [[ $EUID == 0 || $(uname -m) != x86_64 ]]; then
    echo "Use an ordinary x86-64 Ubuntu user." >&2
    exit 1
fi
mkdir -p private/gen4/arm-lab
cd private/gen4/arm-lab
mkdir -p packages tools build kernel vm
for tool in curl python3 debugfs mkfs.fat apt-get dpkg-deb; do command -v "$tool"; done

vm=(qemu-system-arm qemu-system-common qemu-system-data qemu-utils libfdt1 libpmem1
    librdmacm1 libibverbs1 libslirp0 liburing2 libaio1 libndctl6 libdaxctl1
    libnl-route-3-200 device-tree-compiler)
build=(binutils-arm-linux-gnueabi gcc-11-arm-linux-gnueabi cpp-11-arm-linux-gnueabi mtools)
(
    cd packages
    apt-get download bubblewrap "${vm[@]}" "${build[@]}"
)
unpack() {
    local dest=$1 pkg
    shift
    for pkg in "$@"; do
        local matches=(packages/"$pkg"_*.deb)
        if [[ ${#matches[@]} -ne 1 ]]; then
            echo "Expected a single $pkg package in packages/" >&2
            exit 1
        fi
        dpkg-deb --extract "${matches[0]}" "$dest"
    done
}
unpack vm "${vm[@]}"
unpack build "${build[@]}"
dpkg-deb --fsys-tarfile packages/bubblewrap_*.deb |
    tar -x -C tools --strip-components=3 ./usr/bin/bwrap

base='https://android.googlesource.com/platform/prebuilts/qemu-kernel/+/refs/heads/android10-qpr1-c-release/arm/3.18'
curl --proto '=https' -fsS "$base/?format=JSON" > kernel/tree.json
curl --proto '=https' -fsS "$base/kernel-qemu2?format=TEXT" | base64 -d > kernel/download
python3 -I - <<'PY'
import hashlib, json, pathlib
kernel = pathlib.Path("kernel/download")
data = kernel.read_bytes()
tree = json.loads(pathlib.Path("kernel/tree.json").read_text().split("\n", 1)[1])
ids = [entry["id"] for entry in tree["entries"] if entry["name"] == "kernel-qemu2"]
blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
if ids != [blob]:
    raise SystemExit("AOSP kernel and Git tree disagree")
kernel.replace("kernel/arm-3.18")
PY
tools/bwrap --version
LD_LIBRARY_PATH="$PWD/vm/usr/lib/x86_64-linux-gnu:$PWD/vm/lib/x86_64-linux-gnu" \
    vm/usr/bin/qemu-system-arm --version
build/usr/bin/arm-linux-gnueabi-gcc-11 --version
build/usr/bin/mcopy -V
