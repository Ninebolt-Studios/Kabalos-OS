# Shared helpers for the Kabalos OS tools (sourced, not run).
# shellcheck shell=bash

if [[ -t 1 ]]; then
    K_B=$'\e[1m' K_C=$'\e[1;38;2;62;242;200m' K_Y=$'\e[1;33m' K_R=$'\e[1;31m' K_G=$'\e[1;32m' K_D=$'\e[2m' K_N=$'\e[0m'
else
    K_B='' K_C='' K_Y='' K_R='' K_G='' K_D='' K_N=''
fi
k_step() { printf '\n%s::%s %s%s%s\n' "$K_C" "$K_N" "$K_B" "$*" "$K_N"; }
k_info() { printf '   %s\n' "$*"; }
k_warn() { printf '   %s!%s %s\n' "$K_Y" "$K_N" "$*"; }
k_die()  { printf '%serror:%s %s\n' "$K_R" "$K_N" "$*" >&2; exit 1; }
k_have() { command -v "$1" &>/dev/null; }
k_installed() { pacman -Q "$1" &>/dev/null; }

# Run a command as root: directly, with sudo in a terminal, or with pkexec from the desktop
k_root() {
    if (( EUID == 0 )); then "$@"
    elif [[ -t 0 ]]; then sudo "$@"
    else pkexec "$@"
    fi
}
k_need_root() { (( EUID == 0 )) || k_die "run this with sudo"; }

# The person behind sudo/pkexec (AUR helpers and user settings must run as them)
k_user() {
    if [[ -n ${SUDO_USER:-} && $SUDO_USER != root ]]; then echo "$SUDO_USER"
    elif [[ -n ${PKEXEC_UID:-} ]]; then id -nu "$PKEXEC_UID"
    else id -nu
    fi
}
k_as_user() {   # run as the real user, also when we are root
    local u; u=$(k_user)
    if (( EUID == 0 )) && [[ $u != root ]]; then sudo -u "$u" -H -- "$@"; else "$@"; fi
}

# Install one app from wherever it exists: the repositories, then the AUR (paru), then Flathub.
#   k_install_any <pacman-name> [aur-name] [flatpak-id]
# Returns 0 when it ended up installed.
k_install_any() {
    local pkg=$1 aur=${2:-$1} fp=${3:-}
    if k_installed "$pkg" || { [[ $aur != "$pkg" ]] && k_installed "$aur"; }; then
        k_info "$pkg is already installed"; return 0
    fi
    if pacman -Si "$pkg" &>/dev/null; then
        k_root pacman -S --needed --noconfirm "$pkg" && return 0
    fi
    if [[ -n $aur ]] && k_ensure_paru && [[ $(k_user) != root ]]; then
        k_info "$pkg is not in the repositories, building $aur from the AUR"
        k_as_user paru -S --needed --noconfirm --skipreview "$aur" && return 0
    fi
    if [[ -n $fp ]] && k_have flatpak; then
        k_info "installing $fp from Flathub"
        flatpak install -y --noninteractive flathub "$fp" && return 0
    fi
    k_warn "could not install $pkg"
    return 1
}

k_ensure_paru() {
    k_have paru && return 0
    pacman -Si paru &>/dev/null && k_root pacman -S --needed --noconfirm paru &>/dev/null
    k_have paru
}

# Headers for every installed kernel (needed by DKMS drivers)
k_kernel_headers() {
    local f
    for f in /usr/lib/modules/*/pkgbase; do
        [[ -r $f ]] && echo "$(cat "$f")-headers"
    done | sort -u
}
