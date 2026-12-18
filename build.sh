#!/usr/bin/env bash
# Builds the Kabalos OS ISO. Run as root on Arch Linux (or in an
# archlinux container started with --privileged):
#
#   sudo ./build.sh
#
# Output: out/kabalos-YYYY.MM.DD-x86_64.iso
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-/var/tmp/kabalos-work}
OUT=${OUT:-$HERE/out}
CACHYOS_KEY=F3B607488DB35A47
AUR_PACKAGES=(ckbcomp calamares)

log() { printf '\e[1;36m==> %s\e[0m\n' "$*"; }
die() { printf '\e[1;31m==> %s\e[0m\n' "$*" >&2; exit 1; }
[[ $EUID -eq 0 ]] || { echo "Run as root."; exit 1; }
[[ -f /etc/arch-release ]] || { echo "Run on Arch Linux (or in an archlinux container)."; exit 1; }

log "Installing build tools"
pacman -Syu --noconfirm --needed archiso base-devel git librsvg

log "Trusting the CachyOS signing key"
pacman-key --init
pacman-key --recv-keys "$CACHYOS_KEY" --keyserver hkps://keyserver.ubuntu.com
pacman-key --lsign-key "$CACHYOS_KEY"

rm -rf "$WORK"
mkdir -p "$WORK/localrepo" "$WORK/aur" "$OUT"

# Calamares from the AUR, with two Kabalos changes:
#  - keep the packagechooser module (the AUR package skips it; our Desktop,
#    Kernel, Boot loader, Anti-cheat and DNS pages need it)
#  - a search box on the Apps page (calamares/netinstall-search.py). If that
#    patch doesn't apply or build, the standard Apps page is built instead.
build_calamares() {
    local dir=$1 src
    sed -i '/^[[:space:]]*packagechooser$/d' "$dir/PKGBUILD"
    grep -qE '^[[:space:]]*packagechooser$' "$dir/PKGBUILD" && die "could not enable packagechooser in calamares"
    pacman -S --needed --noconfirm python >/dev/null
    ( cd "$dir" && sudo -u builder makepkg -so --noconfirm --needed --skippgpcheck )
    src=$(find "$dir/src" -maxdepth 1 -type d -name 'calamares-*' | head -n1)
    # kpmcore 26 calls btrfs "Btrfs", but Calamares' fstab, initcpiocfg and
    # bootloader steps look for "btrfs": hand them lowercase names.
    if grep -q 'return FileSystem::nameForType( t, { QStringLiteral( "C" ) } );' "$src/src/libcalamares/partition/FileSystem.cpp"; then
        sed -i 's/return FileSystem::nameForType( t, { QStringLiteral( "C" ) } );/return FileSystem::nameForType( t, { QStringLiteral( "C" ) } ).toLower();/' \
            "$src/src/libcalamares/partition/FileSystem.cpp"
        log "calamares: filesystem names lowercased"
    else
        log "warning: calamares filesystem-name fix did not apply"
    fi
    if [[ -n $src ]] && sudo -u builder python3 "$HERE/calamares/netinstall-search.py" "$src" \
        && ( cd "$dir" && sudo -u builder makepkg -ei --noconfirm --needed --skippgpcheck ); then
        log "calamares built with the Apps search box"
    else
        log "warning: Apps search box didn't build; building the standard Calamares"
        ( cd "$dir" && rm -rf src pkg ./*.pkg.tar.zst \
            && sudo -u builder makepkg -si --noconfirm --needed --skippgpcheck )
    fi
}

# ---------------------------------------------------------------- AUR
log "Building installer packages from the AUR: ${AUR_PACKAGES[*]}"
id builder &>/dev/null || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/99-builder
chown builder: "$WORK/aur"
for pkg in "${AUR_PACKAGES[@]}"; do
    sudo -u builder git clone --depth 1 "https://aur.archlinux.org/$pkg.git" "$WORK/aur/$pkg"
    if [[ $pkg == calamares ]]; then
        build_calamares "$WORK/aur/$pkg"
    else
        ( cd "$WORK/aur/$pkg" && sudo -u builder makepkg -si --noconfirm --needed --skippgpcheck )
    fi
    cp "$WORK/aur/$pkg"/*.pkg.tar.zst "$WORK/localrepo/"
done
repo-add "$WORK/localrepo/kabalos-local.db.tar.gz" "$WORK/localrepo/"*.pkg.tar.zst

# ------------------------------------------------------------ profile
log "Assembling the archiso profile"
P=$WORK/profile
cp -r /usr/share/archiso/configs/releng "$P"

# drop releng's console-only live setup (networkd/iwd, root autologin, ...)
find "$P/airootfs/etc/systemd/system" -type l -delete
rm -rf "$P/airootfs/etc/systemd/network" "$P/airootfs/etc/systemd/system/getty@tty1.service.d" \
       "$P/airootfs/etc/motd" "$P/airootfs/root/.automated_script.sh"

# our files on top
cp -r "$HERE/iso/airootfs/." "$P/airootfs/"
cp "$HERE/iso/packages.x86_64" "$P/packages.x86_64"
# the live system gets the same tuning as installed systems
( cd "$HERE/iso/airootfs/usr/share/kabalos/target" && \
  find . -type f ! -path './etc/pacman.d/*' ! -name 'kabalos-update*' ! -name 'kabalos-anticheat*' \
       ! -name 'kabalos-firstlogin*' ! -name 'kabalos-undo*' ! -name 'kabalos-power.service' ! -name 'kabalos-hub.desktop' \
       -exec cp -a --parents {} "$P/airootfs/" \; )

# branding images
B=$P/airootfs/etc/calamares/branding/kabalos
rsvg-convert -w 256 -h 256 "$HERE/branding/logo.svg" -o "$B/logo.png"
rsvg-convert -w 512 -h 512 "$HERE/branding/logo.svg" -o "$B/welcome.png"
for s in 48 64 128 256; do
    install -d "$P/airootfs/usr/share/icons/hicolor/${s}x${s}/apps"
    rsvg-convert -w $s -h $s "$HERE/branding/logo.svg" -o "$P/airootfs/usr/share/icons/hicolor/${s}x${s}/apps/kabalos.png"
done
install -Dm644 "$HERE/branding/logo.svg" "$P/airootfs/usr/share/icons/hicolor/scalable/apps/kabalos.svg"
# the installed system gets the same icons, plus the "kabalos" icon theme:
# Breeze with our logo as the app menu (start-here) button, like CachyOS
TI=$P/airootfs/usr/share/kabalos/target/usr/share/icons
mkdir -p "$TI"
cp -r "$P/airootfs/usr/share/icons/hicolor" "$TI/"
# "kabalos" (dark look) builds on Breeze Dark, whose icons are light so they show
# on dark panels; "kabalos-light" builds on Breeze. kabalos-theme switches them.
for d in "$P/airootfs/usr/share/icons" "$TI"; do
  for it in kabalos:breeze-dark,breeze,hicolor:Kabalos kabalos-light:breeze,hicolor:"Kabalos Light"; do
    IFS=: read -r iname inherits ititle <<<"$it"
    install -d "$d/$iname/scalable/places"
    cat > "$d/$iname/index.theme" <<THEME
[Icon Theme]
Name=$ititle
Comment=Breeze with the Kabalos OS logo
Inherits=$inherits
Directories=scalable/places

[scalable/places]
Size=48
MinSize=8
MaxSize=512
Type=Scalable
Context=Places
THEME
    for n in start-here start-here-symbolic start-here-kde start-here-kde-symbolic \
             start-here-kde-plasma start-here-kde-plasma-symbolic distributor-logo distributor-logo-symbolic; do
        install -m644 "$HERE/branding/logo.svg" "$d/$iname/scalable/places/$n.svg"
    done
  done
done
# fastfetch logo (made by branding/make-fastfetch-logo.py)
install -Dm644 "$HERE/branding/fastfetch-logo.txt" "$P/airootfs/usr/share/kabalos/target/usr/share/kabalos/fastfetch/logo.txt"
install -Dm644 "$HERE/branding/fastfetch-logo.txt" "$P/airootfs/usr/share/kabalos/fastfetch/logo.txt"

# Kabalos artwork: wallpapers, boot menu and boot splash (branding/make-artwork.py)
pacman -S --needed --noconfirm python python-pillow >/dev/null
ART=$WORK/artwork
python3 "$HERE/branding/make-artwork.py" "$ART"
T2=$P/airootfs/usr/share/kabalos/target
for R in "$P/airootfs" "$T2"; do
    install -d "$R/usr/share/wallpapers" "$R/usr/share/backgrounds/kabalos"
    cp -r "$ART/wallpapers/." "$R/usr/share/wallpapers/"
    cp "$ART"/backgrounds/*.png "$R/usr/share/backgrounds/kabalos/"
    for k in dark light; do
        install -d "$R/usr/share/plasma/look-and-feel/org.kabalos.$k/contents/previews"
        cp "$ART"/lookandfeel/$k/* "$R/usr/share/plasma/look-and-feel/org.kabalos.$k/contents/previews/"
    done
done
install -d "$T2/usr/share/kabalos/boot/refind" "$T2/usr/share/kabalos/plymouth"
cp "$ART/boot/background.png" "$T2/usr/share/kabalos/boot/"
cp "$ART"/boot/refind/*.png "$T2/usr/share/kabalos/boot/refind/"
cp "$ART/plymouth/watermark.png" "$T2/usr/share/kabalos/plymouth/"
# the app list of the installer's Apps page, for Kabalos Hub
install -Dm644 "$HERE/iso/airootfs/etc/calamares/modules/netinstall.conf" "$T2/usr/share/kabalos/apps.yaml"

# enabled services in the live system
W=$P/airootfs/etc/systemd/system
mkdir -p "$W/multi-user.target.wants"
ln -sf /usr/lib/systemd/system/NetworkManager.service "$W/multi-user.target.wants/NetworkManager.service"
ln -sf /etc/systemd/system/pacman-init.service "$W/multi-user.target.wants/pacman-init.service"
ln -sf /etc/systemd/system/kabalos-live-setup.service "$W/multi-user.target.wants/kabalos-live-setup.service"
ln -sf /usr/lib/systemd/system/sddm.service "$W/display-manager.service"

# keep the live image small: no docs, man pages or non-English translations
# (Calamares's own translations stay, so the installer still speaks every language)
sed -i '/^\[options\]/a NoExtract = usr/share/doc/* usr/share/man/* usr/share/info/* usr/share/help/* usr/share/gtk-doc/*\nNoExtract = usr/share/locale/* !usr/share/locale/locale.alias !usr/share/locale/en* !usr/share/locale/*/LC_MESSAGES/calamares*' "$P/pacman.conf"
# strongest squashfs compression (xz + x86 filter, 1 MiB blocks)
sed -i "s/^airootfs_image_tool_options=.*/airootfs_image_tool_options=('-comp' 'xz' '-Xbcj' 'x86' '-b' '1M' '-Xdict-size' '1M')/" "$P/profiledef.sh"

# repositories used to build the ISO: Arch + multilib + CachyOS (generic) + our AUR builds
cat >> "$P/pacman.conf" <<CONF

[multilib]
Include = /etc/pacman.d/mirrorlist

[cachyos]
Server = https://mirror.cachyos.org/repo/\$arch/\$repo

[kabalos-local]
SigLevel = Optional TrustAll
Server = file://$WORK/localrepo
CONF

# CachyOS's Easy Anti-Cheat setup tools (GPL, from cachyos-settings) for
# kabalos-anticheat. Only these two scripts are used, not CachyOS's tuning.
log "Adding eac-setup and eac-status from cachyos-settings"
eac=$WORK/eac; mkdir -p "$eac/db"
pacman --config "$P/pacman.conf" --dbpath "$eac/db" -Sy >/dev/null
pacman --config "$P/pacman.conf" --dbpath "$eac/db" -Swdd --noconfirm --cachedir "$eac" cachyos-settings
bsdtar -xf "$eac"/cachyos-settings-*.pkg.tar.zst -C "$eac" usr/bin/eac-setup usr/bin/eac-status
T=$P/airootfs/usr/share/kabalos/target/usr/local/bin
install -Dm755 "$eac/usr/bin/eac-setup" "$T/eac-setup"
install -Dm755 "$eac/usr/bin/eac-status" "$T/eac-status"

# names, labels and boot menu text
sed -i \
    -e 's/^iso_name=.*/iso_name="kabalos"/' \
    -e 's/^iso_label=.*/iso_label="KABALOS_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"/' \
    -e 's/^iso_publisher=.*/iso_publisher="Kabalos OS <https:\/\/github.com\/Ninebolt-Studios\/Kabalos-OS>"/' \
    -e 's/^iso_application=.*/iso_application="Kabalos OS Live\/Install medium"/' \
    "$P/profiledef.sh"
grep -rl "Arch Linux" "$P/efiboot" "$P/syslinux" "$P/grub" 2>/dev/null | xargs -r sed -i 's/Arch Linux/Kabalos OS/g'

# executable files keep their mode (mkarchiso resets permissions otherwise)
{
    echo 'file_permissions+=('
    ( cd "$P/airootfs" && find usr/local/bin usr/share/kabalos -type f -perm -u+x -printf '  ["/%p"]="0:0:755"\n' )
    echo '  ["/etc/skel/Desktop/kabalos-install.desktop"]="0:0:755"'
    echo ')'
} >> "$P/profiledef.sh"

# ---------------------------------------------------------------- ISO
log "Building the ISO (this takes a while)"
mkarchiso -v -w "$WORK/build" -o "$OUT" "$P"
( cd "$OUT" && sha256sum kabalos-*.iso > SHA256SUMS )
log "Done: $(ls "$OUT"/kabalos-*.iso)"
