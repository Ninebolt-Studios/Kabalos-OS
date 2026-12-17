#!/usr/bin/env bash
# Builds and signs linux-kabalos. Run as root in an archlinux container.
#   KABALOS_SIGNING_KEY  ASCII-armored private GPG key used to sign packages
# Output: kernel/out/*.pkg.tar.zst and .sig
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/out

pacman -Syu --noconfirm --needed base-devel git pacman-contrib bc cpio gettext libelf pahole perl python \
    rust rust-bindgen rust-src xxhash xz zstd clang
id builder &>/dev/null || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/99-builder

work=/home/builder/linux-kabalos
rm -rf "$work"; cp -r "$HERE/linux-kabalos" "$work"; chown -R builder: "$work"
mkdir -p "$OUT"
keyfile=/home/builder/signing-key.asc
if [[ -n "${KABALOS_SIGNING_KEY:-}" ]]; then
    install -m600 -o builder /dev/null "$keyfile"
    printf '%s\n' "$KABALOS_SIGNING_KEY" > "$keyfile"
fi

sudo -u builder bash -eu <<SH
cd "$work"
# kernel.org and Arch signing keys from the PKGBUILD
for k in \$(sed -n '/^validpgpkeys=(/,/)/p' PKGBUILD | grep -oE '[0-9A-F]{40}'); do
    gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys "\$k" || gpg --keyserver hkps://keys.openpgp.org --recv-keys "\$k"
done
updpkgsums
if [[ -s $keyfile ]]; then
    gpg --batch --import "$keyfile"
    sign=(--sign --key "\$(gpg --list-secret-keys --with-colons | awk -F: '/^fpr/{print \$10; exit}')")
else
    echo "warning: KABALOS_SIGNING_KEY not set, packages are NOT signed" >&2
    sign=()
fi
MAKEFLAGS="-j\$(nproc)" makepkg --noconfirm --syncdeps "\${sign[@]}"
SH
rm -f "$keyfile"
cp "$work"/*.pkg.tar.zst* "$OUT/"
ls -la "$OUT"

# Kabalos package repository (database signed with the same key)
cd "$OUT"
repo_sign=()
if [[ -n "${KABALOS_SIGNING_KEY:-}" ]]; then
    printf '%s\n' "$KABALOS_SIGNING_KEY" | gpg --batch --import 2>/dev/null
    repo_sign=(--sign --key "$(gpg --list-secret-keys --with-colons | awk -F: '/^fpr/{print $10; exit}')")
fi
repo-add "${repo_sign[@]}" kabalos.db.tar.gz ./*.pkg.tar.zst
# GitHub release assets can't be symlinks
for f in kabalos.db kabalos.files kabalos.db.sig kabalos.files.sig; do
    [[ -L $f ]] && cp --remove-destination "$(readlink -f "$f")" "$f"
done
ls -la
