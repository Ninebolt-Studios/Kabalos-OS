import QtQuick 2.15
import calamares.slideshow 1.0

Presentation {
    id: presentation

    function nextSlide() { presentation.goToNextSlide(); }

    // paint the whole slideshow area, not just the slide, so no light frame shows around it
    Rectangle {
        anchors.fill: parent
        z: -1
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0a1215" }
            GradientStop { position: 1.0; color: "#0f2a30" }
        }
    }

    Timer {
        interval: 7000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: nextSlide()
    }

    component Card: Slide {
        property string heading
        property string body
        Item {
            anchors.fill: parent
            Column {
                anchors.centerIn: parent
                width: parent.width * 0.75
                spacing: 18
                Text { text: heading; color: "#3ef2c8"; font.pixelSize: 34; font.bold: true; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
                Text { text: body; color: "#cfe9e4"; font.pixelSize: 18; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; lineHeight: 1.3 }
            }
        }
    }

    Card { heading: "Welcome to Kabalos OS"; body: "Arch Linux, tuned to the last cycle. Sit back while we build a system made for your exact hardware." }
    Card { heading: "Built for your CPU"; body: "We detected your processor and are installing packages compiled for it: x86-64-v3, x86-64-v4 or AMD Zen 4/5. More speed from the same hardware." }
    Card { heading: "Our own kernel"; body: "linux-kabalos runs the BORE scheduler at 1000 Hz with full preemption, so your desktop and games stay responsive even under heavy load." }
    Card { heading: "Powered by CachyOS"; body: "Optimized packages and kernels by the CachyOS project. We offer a kernel from them, but we also have our own." }
    Card { heading: "Your DNS, your choice"; body: "Lookups go through the DNS you picked (Cloudflare, Google, Quad9, AdGuard or Mullvad), encrypted when your network allows it. Switch any time with: sudo kabalos-dns set <name>" }
    Card { heading: "Meet Kabalos Hub"; body: "After the first start, Kabalos Hub opens: updates, apps, gaming, drivers, kernels, Secure Boot and your desktop's look, all in one place." }
    Card { heading: "Every update can be undone"; body: "Before each update, Kabalos OS saves a snapshot of the system. If something breaks, click Undo in Kabalos Hub, or pick Undo last update in the boot menu." }
    Card { heading: "Game mode and Lite mode"; body: "Game mode gives games full speed while they run. Lite mode frees memory on smaller PCs. On laptops, the battery saver kicks in when you unplug." }
    Card { heading: "Drivers handled"; body: "NVIDIA, AMD and Intel graphics drivers are picked and installed automatically, including 32-bit libraries for Steam." }
    Card { heading: "Tuned out of the box"; body: "zram compressed swap, the right I/O scheduler per drive, BBR networking, ananicy-cpp process priorities and btrfs with zstd compression." }
    Card { heading: "Ready for anti-cheat games"; body: "Turned on anti-cheat? After the first start, open Set up anti-cheat to get Fortnite and other Easy Anti-Cheat games working." }
    Card { heading: "The whole Arch world"; body: "Use pacman, the AUR with paru, and Flatpak. Everything you build yourself is compiled with -march=native." }

    function onActivate() { presentation.currentSlide = 0; }
    function onLeave() { }
}
