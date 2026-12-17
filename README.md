# Kabalos OS

An Arch Linux–based distribution tuned for speed and low memory use, with its own kernel.
It has a graphical **Calamares** installer, packages optimized for your CPU,
automatic GPU drivers, a choice of 13 desktops and 4 boot loaders.

| | |
|---|---|
| Base | Arch Linux (rolling) |
| Installer | Calamares, online install with pacstrap |
| CPU optimization | `znver4`, `x86-64-v4`, `x86-64-v3` or generic, detected at install |
| Kernels | **linux-kabalos** (our own: BORE, 1000 Hz, full preemption; default), linux-cachyos, linux-zen, linux, linux-lts |
| DNS | picked in the installer: Cloudflare (default), Google, Quad9, AdGuard, Mullvad or automatic; DNS over TLS when possible |
| Anti-cheat | optional Fortnite / Easy Anti-Cheat v2 boot entry (CachyOS-signed `linux-cachyos-eac`) |
| Desktops | KDE Plasma (default), GNOME, COSMIC, Xfce, Cinnamon, MATE, Budgie, LXQt, Hyprland, Niri, Sway, i3, none |
| Boot loaders | Limine (default), systemd-boot, GRUB, rEFInd |
| Filesystems | btrfs + zstd with subvolumes (default), ext4, xfs, f2fs; optional LUKS encryption |

## What makes it fast

- **CPU-optimized packages.** `kabalos-cpu-level` asks the dynamic loader which
  x86-64 levels the CPU supports, and the installer puts the matching
  [CachyOS](https://cachyos.org) repositories in front of the Arch ones.
  If they can't be reached it steps down a level, and finally to plain Arch.
- **Kernel:** `linux-kabalos`, built by us from the Arch Linux kernel with the BORE scheduler and the settings in `kernel/kabalos.config`.
- **Low RAM use:** zram swap (zstd, sized like your RAM) with swappiness 150 so idle
  pages are compressed early; zswap off so memory isn't compressed twice; MGLRU with
  `min_ttl_ms=1000` against thrashing; THP on `madvise` with `max_ptes_none=409`
  to avoid huge-page bloat; KDE's Baloo file indexer off; journal capped at 256 MB.
  For the smallest footprint, choose LXQt, Xfce, Sway, i3 or no desktop.
- **Storage:** I/O scheduler per drive type (none for NVMe, mq-deadline for SSDs, BFQ for hard drives),
  `noatime`, btrfs `compress=zstd:1` and `discard=async`, weekly `fstrim`.
- **Network:** BBR and `fq`, TCP Fast Open.
- **Desktop and gaming:** ananicy-cpp process priorities, `vm.max_map_count` raised for Proton,
  split-lock mitigation off, watchdogs off, faster shutdown timeouts, systemd-oomd.
- **Your own builds:** `makepkg` uses `-march=native`, all cores, and multithreaded zstd.
- **Drivers:** `kabalos-postinstall` reads `lspci` and installs NVIDIA open
  modules (Turing and newer) or nouveau, AMD or Intel Mesa and Vulkan with 32-bit libraries, VM guest tools,
  and enables the right display manager.

## Layout

```
.
├── build.sh                       builds the ISO (run on Arch, as root)
├── branding/logo.svg
├── website/                       project website (index.html, favicon.svg)
├── cloudflare/                    deploys the website to Cloudflare Workers
├── .github/workflows/             ISO build
├── kernel/                        linux-kabalos: config, PKGBUILD generator, build script
└── iso/
    ├── packages.x86_64            packages on the live ISO
    └── airootfs/                  files added to the live system
        ├── etc/calamares/         installer: settings, modules, branding, slideshow
        ├── usr/local/bin/         live-only scripts (pacstrap step, live user, launcher)
        └── usr/share/kabalos/target/   copied into every installed system:
            ├── etc/…              sysctl, udev, zram, makepkg, pacman hooks
            └── usr/local/bin/     kabalos-cpu-level, kabalos-pacman-conf,
                                   kabalos-bootloader, kabalos-postinstall
```

`build.sh` starts from archiso's `releng` profile, overlays `iso/`, builds
`calamares` and `ckbcomp` from the AUR into a local repository, and runs `mkarchiso`.

### How an install runs

1. Welcome, locale, keyboard, then the **Desktop**, **Kernel**, **Boot loader**, **Anti-cheat** and **DNS** pages
   (later, after user setup, an optional **Apps** page with a search box: games, browsers, chat, media, office, dev tools)
2. Partitioning and user setup
3. `kabalos-pacstrap`: ranks mirrors, picks the CPU level, and runs pacstrap for the base system
4. Calamares installs the chosen desktop; `kabalos-kernel` installs the chosen kernel (falling back to linux-zen
   if its repository can't be reached); then users, locale and the initramfs are set up; `kabalos-dns` sets the DNS
5. `kabalos-bootloader install <choice>` sets up the boot loader
6. `kabalos-postinstall` installs GPU drivers and enables services

A pacman hook keeps systemd-boot, Limine and rEFInd entries (or `grub.cfg`) up to date when kernels change.

## Build it yourself

**GitHub Actions:** the *Build Kabalos OS ISO* workflow builds on every change,
weekly, or when you start it by hand from the Actions tab. The ISO is attached to the run as an artifact.

**On Arch Linux:**

```bash
sudo ./build.sh
```

**On any Linux with Docker:**

```bash
docker run --rm --privileged -v "$PWD:/src" archlinux:latest /src/build.sh
```

The ISO and `SHA256SUMS` end up in `out/`. You need about 15 GB of free space.

**Test in a VM:**

```bash
qemu-system-x86_64 -enable-kvm -m 4G -smp 4 -bios /usr/share/ovmf/x64/OVMF.4m.fd \
  -cdrom out/kabalos-*.iso -drive file=disk.qcow2,if=virtio
```

## The Kabalos kernel

`linux-kabalos` is Arch Linux's kernel (same source, same fixes) with:

- the [BORE scheduler](https://github.com/firelzrd/bore-scheduler) for responsiveness under load,
- a 1000 Hz timer and full preemption for lower input and audio latency,
- THP on `madvise`, multi-gen LRU on, zswap off by default (Kabalos OS uses zram),
- NTSYNC for faster Wine and Proton, and sched_ext for trying other schedulers.

`kernel/update.sh` regenerates `kernel/linux-kabalos/PKGBUILD` for the newest Arch kernel.
The **Build Kabalos kernel** workflow checks for one every day, builds it, signs it and
publishes it to the Kabalos package repository: the `repo` release of this repository, which
pacman reads as

```
[kabalos]
Server = https://github.com/Ninebolt-Studios/Kabalos-OS/releases/download/repo
```

Packages and the database are signed with the Kabalos key
(`3AEB 9DB7 80E5 8378 A11D  247F 8AB8 8769 9817 D302`), shipped in
`/usr/share/pacman/keyrings/kabalos.gpg`.

To change kernel settings, edit `kernel/kabalos.config` and run the workflow with a higher
`pkgrel`.

**Setup (once):** the repository must be public so pacman can download from it, and the
private signing key must be saved as the Actions secret `KABALOS_SIGNING_KEY`
(Settings → Secrets and variables → Actions).

## Fortnite and Easy Anti-Cheat games

Easy Anti-Cheat Linux v2 only runs on a kernel signed with a key Epic trusts, with Secure Boot,
TPM 2.0 and an IOMMU. A kernel we build ourselves isn't trusted by Epic, so Kabalos OS adds
CachyOS's Epic-trusted `linux-cachyos-eac` kernel as a **second boot entry** just for these
games; `linux-kabalos` stays your everyday kernel.

- In the installer, choose **Get ready for Fortnite** on the *Anti-cheat games* page,
  or later run `kabalos-anticheat enable`.
- After the first start, open **Set up anti-cheat** (or run `kabalos-anticheat setup`). It runs
  CachyOS's `eac-setup`, which enrolls the Secure Boot keys (your firmware must be in Setup Mode),
  signs your normal kernels and boot loader with your own key and adds the EAC entry.
- To play, run `kabalos-anticheat play`. It restarts into the anti-cheat entry once.
  `kabalos-anticheat status` checks every requirement.

Supported with systemd-boot, rEFInd and GRUB. If you picked Limine together with anti-cheat, the
installer uses systemd-boot. More details: [CachyOS EAC guide](https://wiki.cachyos.org/configuration/easy_anti_cheat/).

## Updating

```bash
kabalos-update            # system packages, AUR (paru) and Flatpak in one go
kabalos-update --check    # list what's waiting
kabalos-update -y --clean # no questions, then trim the package cache and orphans
kabalos-update --mirrors  # re-rank Arch mirrors first
```

Before updating, it shows Arch Linux news posted since your last update, in case a
manual step is needed. It refreshes the signing keys first so new keys never break an update,
lists new `.pacnew` config files, and tells you when a restart is needed (kernel, drivers,
systemd, glibc or Mesa updated). A user timer checks every 6 hours and shows a desktop
notification when updates are ready. **Update Kabalos OS** in the app menu runs it in a terminal.

## After installing

```bash
kabalos-cpu-level                                        # shows the level in use
sudo kabalos-pacman-conf v3 | sudo tee /etc/pacman.conf  # switch level (znver4|v4|v3|generic|arch)
sudo pacman -Syyu
sudo kabalos-bootloader refresh                          # rewrite boot entries
kabalos-dns list                                         # DNS choices
sudo kabalos-dns set quad9                               # switch DNS (auto to use your router's)
```

## Website

The site in `website/` runs on Cloudflare Workers: https://kabalos-os.washandrenewlaundry.workers.dev

To deploy a change:

```bash
node cloudflare/build-worker.mjs
npx wrangler deploy --config cloudflare/wrangler.jsonc
```

`build-worker.mjs` bundles the page and favicon into one Worker script, so no asset upload is needed.
The Worker also serves the ISO from the site itself at `/download/kabalos-latest-x86_64.iso`
(and `/download/SHA256SUMS`), streamed from the `iso` release that the ISO workflow publishes.

## Notes

- Installing needs internet: it fetches current packages instead of copying the live image.
  That is why the ISO is small: the live session only carries the installer, a minimal
  Plasma desktop and the firmware needed for graphics and Wi-Fi.
- Limine and systemd-boot need UEFI. On BIOS PCs the installer falls back to GRUB.
- Optimized packages and kernels by the CachyOS project. We offer a kernel from them
  (`linux-cachyos`, and `linux-cachyos-eac` for anti-cheat), but we also have our own, `linux-kabalos`.
  `eac-setup` also comes from CachyOS.
  Kabalos OS is not affiliated with CachyOS or Arch Linux.
