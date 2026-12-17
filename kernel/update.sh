#!/usr/bin/env bash
# Regenerates linux-kabalos/PKGBUILD for the newest kernel in Arch Linux,
# with the matching BORE patch. Usage: kernel/update.sh [pkgrel]
set -euo pipefail
cd "$(dirname "$0")"
ARCH_RAW=https://gitlab.archlinux.org/archlinux/packaging/packages/linux/-/raw/main
BORE_REPO=https://github.com/firelzrd/bore-scheduler
pkgrel=${1:-1}

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$ARCH_RAW/PKGBUILD" -o "$tmp/PKGBUILD"
curl -fsSL "$ARCH_RAW/config.x86_64" -o linux-kabalos/config.x86_64
cp kabalos.config linux-kabalos/kabalos.config

pkgver=$(sed -n 's/^pkgver=//p' "$tmp/PKGBUILD")
major=$(cut -d. -f1,2 <<<"$pkgver")
# BORE for a standard (vanilla/Arch) kernel, straight from its author
git clone -q --depth 1 --filter=blob:none --sparse "$BORE_REPO" "$tmp/bore"
git -C "$tmp/bore" sparse-checkout set patches/stable >/dev/null
bore_commit=$(git -C "$tmp/bore" rev-parse HEAD)
bore_file=$(cd "$tmp/bore/patches/stable" && ls | grep -E "^0001-linux${major//./\\.}([.-]).*-bore-.*\.patch$" | sort -V | tail -n1 || true)
[[ -n $bore_file ]] \
    || { echo "No BORE patch for Linux $major yet; keeping the current PKGBUILD." >&2; exit 3; }

{
    sed -e "s/@PKGVER@/$pkgver/" -e "s/@PKGREL@/$pkgrel/" \
        -e "s/@BORE_COMMIT@/$bore_commit/" -e "s|@BORE_FILE@|$bore_file|" linux-kabalos/PKGBUILD.in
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

echo "linux-kabalos $pkgver-$pkgrel (BORE $bore_file from firelzrd/bore-scheduler@${bore_commit:0:12})"
