#!/usr/bin/env bash
# Regenerates linux-kabalos/PKGBUILD for the newest kernel in Arch Linux,
# with the matching BORE patch. Usage: kernel/update.sh [pkgrel]
set -euo pipefail
cd "$(dirname "$0")"
ARCH_RAW=https://gitlab.archlinux.org/archlinux/packaging/packages/linux/-/raw/main
PATCHES=https://github.com/CachyOS/kernel-patches
pkgrel=${1:-1}

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$ARCH_RAW/PKGBUILD" -o "$tmp/PKGBUILD"
curl -fsSL "$ARCH_RAW/config.x86_64" -o linux-kabalos/config.x86_64
cp kabalos.config linux-kabalos/kabalos.config

pkgver=$(sed -n 's/^pkgver=//p' "$tmp/PKGBUILD")
major=$(cut -d. -f1,2 <<<"$pkgver")
bore_commit=$(git ls-remote "$PATCHES" HEAD | cut -f1)
curl -fsI "https://raw.githubusercontent.com/CachyOS/kernel-patches/$bore_commit/$major/sched/0001-bore-cachy.patch" >/dev/null \
    || { echo "No BORE patch for Linux $major yet; keeping the current PKGBUILD." >&2; exit 3; }

{
    sed -e "s/@PKGVER@/$pkgver/" -e "s/@PKGREL@/$pkgrel/" \
        -e "s/@MAJOR@/$major/" -e "s/@BORE_COMMIT@/$bore_commit/" linux-kabalos/PKGBUILD.in
    echo
    # Arch's packaging functions, unchanged (no -docs package)
    awk '/^_package\(\) \{/{p=1} /^_package-docs\(\) \{/{p=0} p' "$tmp/PKGBUILD"
    cat <<'TAIL'
pkgname=("$pkgbase" "$pkgbase-headers")
for _p in "${pkgname[@]}"; do
  eval "package_$_p() {
    $(declare -f "_package${_p#$pkgbase}")
    _package${_p#$pkgbase}
  }"
done
TAIL
} > linux-kabalos/PKGBUILD

echo "linux-kabalos $pkgver-$pkgrel (BORE from CachyOS/kernel-patches@${bore_commit:0:12})"
