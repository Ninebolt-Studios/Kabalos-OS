#!/usr/bin/env python3
"""Kabalos Hub: one place for updates, undo, apps, gaming, drivers, kernels,
Secure Boot, performance modes, the Kabalos look and the doctor.

Every button runs one of the kabalos-* command-line tools, so anything the Hub
does can also be done in a terminal. Changes to the system go through
pkexec and /usr/local/lib/kabalos/hub-root, which only allows those tools.
"""
import os
import re
import shutil
import subprocess
import sys

from PyQt6.QtCore import QProcess, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap, QTextCursor
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QStackedWidget,
    QVBoxLayout, QWidget,
)

HUB_ROOT = "/usr/local/lib/kabalos/hub-root"
APPS_YAML = "/usr/share/kabalos/apps.yaml"
SNAP_INDEX = "/var/lib/kabalos/snapshots.list"
LNF = "/usr/share/plasma/look-and-feel/org.kabalos.{}/contents/previews/preview.png"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
VERSION = "1.0"


# ----------------------------------------------------------------- helpers
def sh(*cmd, timeout=30):
    """Run a command, return its output ('' when it fails or is missing)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return ANSI.sub("", r.stdout)
    except (OSError, subprocess.SubprocessError):
        return ""


def keyvals(text):
    out = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def read(path, default=""):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return default


def installed_packages():
    return set(sh("pacman", "-Qq").split())


def theme_is_dark():
    t = keyvals(sh("kabalos-theme", "status")).get("now", "dark")
    return t != "light"


class Worker(QThread):
    """Runs a function in the background and hands its result to the UI."""
    done = pyqtSignal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn())
        except Exception as e:  # noqa: BLE001 - shown to the user
            self.done.emit(e)


# ----------------------------------------------------------------- style
def stylesheet(dark):
    c = dict(
        bg="#0b1418", side="#081014", card="#111e23", card2="#16262c", line="#1f3239",
        text="#dcefea", dim="#8aa5a0", accent="#3ef2c8", accent2="#1f8fff", btn="#18292f",
        btnh="#1f363d", sel="#173b3f", warn="#f2c94c", bad="#ff6b6b", ok="#3ef2c8", ontext="#04201a",
    ) if dark else dict(
        bg="#f4f8f7", side="#e9f1f0", card="#ffffff", card2="#f6faf9", line="#d6e3e1",
        text="#15232a", dim="#5d7372", accent="#0f9e80", accent2="#1a6fd6", btn="#eaf2f1",
        btnh="#dcebea", sel="#d3efe9", warn="#a77b00", bad="#d64545", ok="#0f9e80", ontext="#ffffff",
    )
    return c, f"""
    QWidget {{ background: {c['bg']}; color: {c['text']}; font-size: 10.5pt; }}
    #side {{ background: {c['side']}; border-right: 1px solid {c['line']}; }}
    #side QListWidget {{ background: transparent; border: none; outline: none; }}
    #side QListWidget::item {{ padding: 9px 12px; border-radius: 8px; margin: 1px 8px; color: {c['dim']}; }}
    #side QListWidget::item:selected {{ background: {c['sel']}; color: {c['text']}; }}
    #side QListWidget::item:hover:!selected {{ background: {c['btn']}; }}
    #brand {{ font-size: 15pt; font-weight: 700; background: transparent; }}
    #brandsub {{ color: {c['dim']}; background: transparent; }}
    #title {{ font-size: 19pt; font-weight: 700; }}
    #subtitle {{ color: {c['dim']}; }}
    #card {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 14px; }}
    #card QLabel {{ background: transparent; }}
    #cardtitle {{ font-weight: 700; font-size: 11.5pt; }}
    #dim {{ color: {c['dim']}; }}
    #big {{ font-size: 16pt; font-weight: 700; }}
    #ok {{ color: {c['ok']}; font-weight: 600; }}
    #warn {{ color: {c['warn']}; font-weight: 600; }}
    #bad {{ color: {c['bad']}; font-weight: 600; }}
    QPushButton {{ background: {c['btn']}; border: 1px solid {c['line']}; border-radius: 9px;
                   padding: 7px 14px; }}
    QPushButton:hover {{ background: {c['btnh']}; }}
    QPushButton:disabled {{ color: {c['dim']}; }}
    QPushButton#primary {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {c['accent']}, stop:1 {c['accent2']});
                           color: {c['ontext']}; border: none; font-weight: 700; }}
    QPushButton#primary:disabled {{ background: {c['btn']}; color: {c['dim']}; }}
    QPushButton#chip {{ border-radius: 14px; padding: 5px 12px; }}
    QPushButton#chip:checked {{ background: {c['sel']}; border-color: {c['accent']}; }}
    QLineEdit, QComboBox {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 9px; padding: 7px 10px; }}
    QListWidget#list {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 12px; padding: 4px; outline: none; }}
    QListWidget#list::item {{ padding: 8px; border-bottom: 1px solid {c['line']}; }}
    QListWidget#list::item:selected {{ background: {c['sel']}; color: {c['text']}; }}
    QPlainTextEdit {{ background: {c['side']}; border: 1px solid {c['line']}; border-radius: 10px;
                      font-family: monospace; font-size: 9.5pt; }}
    QProgressBar {{ background: {c['card']}; border: none; border-radius: 3px; height: 6px; }}
    QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}
    QScrollArea {{ border: none; }}
    QListWidget#list::indicator {{ width: 16px; height: 16px; border: 2px solid {c['dim']}; border-radius: 5px;
                                   background: {c['card2']}; }}
    QListWidget#list::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle {{ background: {c['line']}; border-radius: 4px; min-height: 30px; min-width: 30px; }}
    QScrollBar::handle:hover {{ background: {c['dim']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    """


# ----------------------------------------------------------------- task runner
class TaskDialog(QDialog):
    """Shows the output of a running command."""

    def __init__(self, parent, title, program, args, on_done=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 480)
        self.on_done = on_done
        lay = QVBoxLayout(self)
        self.head = QLabel(title)
        self.head.setObjectName("cardtitle")
        lay.addWidget(self.head)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setTextVisible(False)
        lay.addWidget(self.bar)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)
        row = QHBoxLayout()
        self.status = QLabel("Working…")
        self.status.setObjectName("dim")
        row.addWidget(self.status, 1)
        self.close_btn = QPushButton("Close")
        self.close_btn.setEnabled(False)
        self.close_btn.clicked.connect(self.accept)
        row.addWidget(self.close_btn)
        lay.addLayout(row)
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        env = self.proc.processEnvironment()
        env.insert("TERM", "dumb")
        self.proc.setProcessEnvironment(env)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(self._error)
        self.proc.start(program, args)

    def _read(self):
        data = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        data = ANSI.sub("", data).replace("\r", "\n")
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.insertPlainText(data)
        self.log.moveCursor(QTextCursor.MoveOperation.End)

    def _finish(self, ok, text):
        self.bar.setRange(0, 1)
        self.bar.setValue(1)
        self.status.setText(text)
        self.status.setObjectName("ok" if ok else "bad")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.close_btn.setEnabled(True)
        if self.on_done:
            self.on_done(ok)

    def _finished(self, code, _status):
        if code == 126 or code == 127:
            self._finish(False, "Cancelled (no password given)")
        else:
            self._finish(code == 0, "Done ✓" if code == 0 else f"Finished with problems (code {code})")

    def _error(self, _err):
        if self.proc.state() == QProcess.ProcessState.NotRunning and not self.close_btn.isEnabled():
            self._finish(False, "Could not start the command")

    def reject(self):   # Esc / window close: only once the command finished
        if self.close_btn.isEnabled():
            super().reject()


# ----------------------------------------------------------------- page base
class Page(QScrollArea):
    title = ""
    subtitle = ""
    icon = "kabalos"

    def __init__(self, hub):
        super().__init__()
        self.hub = hub
        self.setWidgetResizable(True)
        inner = QWidget()
        self.setWidget(inner)
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(32, 26, 32, 26)
        self.body.setSpacing(16)
        t = QLabel(self.title)
        t.setObjectName("title")
        self.body.addWidget(t)
        if self.subtitle:
            s = QLabel(self.subtitle)
            s.setObjectName("subtitle")
            s.setWordWrap(True)
            self.body.addWidget(s)
        self.workers = []
        self.build()
        self.body.addStretch(1)

    # helpers ---------------------------------------------------------
    def card(self, title=None, text=None):
        f = QFrame()
        f.setObjectName("card")
        lay = QVBoxLayout(f)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(8)
        if title:
            t = QLabel(title)
            t.setObjectName("cardtitle")
            lay.addWidget(t)
        if text:
            d = QLabel(text)
            d.setObjectName("dim")
            d.setWordWrap(True)
            lay.addWidget(d)
        return f, lay

    def button(self, text, slot, primary=False):
        b = QPushButton(text)
        if primary:
            b.setObjectName("primary")
        b.clicked.connect(slot)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    def later(self, fn, callback):
        w = Worker(fn, self)
        w.done.connect(lambda r: callback(r) if not isinstance(r, Exception) else None)
        w.finished.connect(lambda: self.workers.remove(w) if w in self.workers else None)
        self.workers.append(w)
        w.start()

    def root(self, title, *args, refresh=True):
        """Run a hub-root action (asks for the password once)."""
        self.hub.run_task(title, "pkexec", [HUB_ROOT, *args], self.refresh if refresh else None)

    def user(self, title, program, *args, refresh=True):
        self.hub.run_task(title, program, list(args), self.refresh if refresh else None)

    def ask(self, title, text):
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def build(self):
        pass

    def refresh(self, *_):
        pass


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


def status_label(text, kind):
    lab = QLabel(text)
    lab.setObjectName({"ok": "ok", "warn": "warn", "fail": "bad", "bad": "bad"}.get(kind, "dim"))
    lab.setWordWrap(True)
    return lab


# ----------------------------------------------------------------- pages
class HomePage(Page):
    title = "Welcome to Kabalos OS"
    subtitle = "Fast, light and made for games. Everything you need to set up your PC is here."
    icon = "go-home"

    def build(self):
        self.grid = QGridLayout()
        self.grid.setSpacing(12)
        self.body.addLayout(self.grid)
        steps, lay = self.card("Get started", "A few clicks and your PC is ready:")
        self.body.addWidget(steps)
        for text, page, primary in (
            ("1.  Update everything", "updates", True),
            ("2.  Set up gaming (Steam, Proton, Heroic…)", "gaming", False),
            ("3.  Secure Boot and anti-cheat for Fortnite", "secureboot", False),
            ("4.  Pick dark, light or automatic", "look", False),
            ("5.  Check the system with the doctor", "doctor", False),
        ):
            b = self.button(text, lambda _=False, p=page: self.hub.show_page(p), primary)
            b.setStyleSheet("text-align: left;")
            lay.addWidget(b)
        tip, tl = self.card("Did you know?")
        tl.addWidget(QLabel("Every update can be undone: Kabalos saves a snapshot first. "
                            "If the PC doesn't start after an update, pick "
                            "“Undo last update” in the boot menu."))
        tl.itemAt(tl.count() - 1).widget().setWordWrap(True)
        tl.itemAt(tl.count() - 1).widget().setObjectName("dim")
        self.body.addWidget(tip)
        self.refresh()

    def refresh(self, *_):
        self.later(self.collect, self.show_info)

    @staticmethod
    def collect():
        osr = keyvals(read("/etc/os-release"))
        cpu = ""
        for line in read("/proc/cpuinfo").splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
        mem = {}
        for line in read("/proc/meminfo").splitlines():
            k, _, v = line.partition(":")
            mem[k] = int(v.split()[0]) if v.split() else 0
        total = mem.get("MemTotal", 0) / 1048576
        used = (mem.get("MemTotal", 0) - mem.get("MemAvailable", 0)) / 1048576
        du = shutil.disk_usage("/")
        gpus = [l.split("\t", 2)[2] for l in sh("kabalos-drivers", "status", "--plain").splitlines()
                if l.startswith("gpu\t")]
        up = float(read("/proc/uptime", "0 0").split()[0])
        return {
            "System": osr.get("PRETTY_NAME", "Kabalos OS").strip('"'),
            "Kernel": os.uname().release,
            "Processor": re.sub(r"\s+", " ", cpu) or "unknown",
            "Graphics": ", ".join(g.split("[")[0].strip() for g in gpus) or "unknown",
            "Memory": f"{used:.1f} GB used of {total:.1f} GB",
            "Disk": f"{du.free / 1e9:.0f} GB free of {du.total / 1e9:.0f} GB",
            "CPU level": sh("kabalos-cpu-level").strip() or "unknown",
            "Desktop": os.environ.get("XDG_CURRENT_DESKTOP", "unknown").replace(":", " "),
            "Up for": f"{int(up // 3600)} h {int(up % 3600 // 60)} min",
        }

    def show_info(self, info):
        clear(self.grid)
        for i, (k, v) in enumerate(info.items()):
            f, lay = self.card()
            a = QLabel(k)
            a.setObjectName("dim")
            b = QLabel(v)
            b.setWordWrap(True)
            b.setStyleSheet("font-weight: 600;")
            lay.addWidget(a)
            lay.addWidget(b)
            self.grid.addWidget(f, i // 3, i % 3)


class UpdatesPage(Page):
    title = "Updates and undo"
    subtitle = ("Update system packages, AUR packages and Flatpak apps together. A snapshot is "
                "saved before every update, so you can always go back.")
    icon = "system-software-update"

    def build(self):
        c, lay = self.card("Updates")
        self.upd = QLabel("Checking…")
        self.upd.setObjectName("dim")
        lay.addWidget(self.upd)
        row = QHBoxLayout()
        row.addWidget(self.button("Update everything", self.update, True))
        row.addWidget(self.button("Check again", self.refresh))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Undo (snapshots)", "Going back restores programs and settings of the "
                           "system to that moment. Your own files in your home folder are never changed.")
        self.snap_state = QLabel("")
        self.snap_state.setObjectName("dim")
        lay.addWidget(self.snap_state)
        self.snaps = QListWidget()
        self.snaps.setObjectName("list")
        self.snaps.setMinimumHeight(190)
        lay.addWidget(self.snaps)
        row = QHBoxLayout()
        row.addWidget(self.button("Undo the last update", self.undo_last, True))
        row.addWidget(self.button("Go back to selected", self.restore_sel))
        row.addWidget(self.button("Delete selected", self.delete_sel))
        row.addWidget(self.button("Save a snapshot now", self.create))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)
        self.refresh()

    def refresh(self, *_):
        self.later(lambda: sh("kabalos-update", "--check", timeout=120), self.show_updates)
        self.snaps.clear()
        rows = [l.split("\t") for l in read(SNAP_INDEX).splitlines() if l.strip()]
        for r in reversed(rows):
            if len(r) < 5:
                continue
            it = QListWidgetItem(f"{r[1]}   ·   {r[4]}" + ("" if r[2] == "auto" else "   (saved by you)"))
            it.setData(Qt.ItemDataRole.UserRole, r[0])
            self.snaps.addItem(it)
        st = sh("kabalos-snapshot", "status").strip()
        self.snap_state.setText(
            "No snapshots yet: one is saved before the next update." if not rows and st.startswith("available")
            else ("Undo needs the Btrfs file system (the installer's default)." if st.startswith("unavailable")
                  else f"{len(rows)} snapshot(s) saved."))

    def show_updates(self, out):
        m = re.search(r"(\d+) update\(s\) available", out)
        n = int(m.group(1)) if m else 0
        self.upd.setText("Everything is up to date." if n == 0 and m else
                         (f"{n} update(s) available." if m else "Couldn't check right now (offline?)."))

    def update(self):
        self.root("Updating Kabalos OS", "update")

    def undo_last(self):
        if self.snaps.count() == 0:
            QMessageBox.information(self, "Undo", "There is no snapshot to go back to yet.")
            return
        if self.ask("Undo the last update?", "Go back to how the system was before the last update? "
                    "Your files are kept. Restart afterwards."):
            self.root("Undoing the last update", "snapshot", "restore", "last", "-y")

    def selected(self):
        it = self.snaps.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def restore_sel(self):
        sid = self.selected()
        if sid and self.ask("Go back?", f"Go back to “{self.snaps.currentItem().text()}”? "
                            "Your files are kept. Restart afterwards."):
            self.root("Going back to a snapshot", "snapshot", "restore", sid, "-y")

    def delete_sel(self):
        sid = self.selected()
        if sid and self.ask("Delete snapshot?", f"Delete “{self.snaps.currentItem().text()}”?"):
            self.root("Deleting a snapshot", "snapshot", "delete", sid)

    def create(self):
        self.root("Saving a snapshot", "snapshot", "create", "Saved-in-Kabalos-Hub")


class AppsPage(Page):
    title = "Apps"
    subtitle = "Pick apps and install them with one click. Apps that aren't in the Arch repositories come from the AUR."
    icon = "plasmadiscover"

    def build(self):
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search apps: steam, discord, obs…")
        self.search.textChanged.connect(self.filter)
        top.addWidget(self.search, 1)
        self.cat = QComboBox()
        self.cat.currentIndexChanged.connect(self.filter)
        top.addWidget(self.cat)
        self.body.addLayout(top)
        self.list = QListWidget()
        self.list.setObjectName("list")
        self.list.setMinimumHeight(420)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.list.itemChanged.connect(self.count)
        self.body.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.sel = QLabel("")
        self.sel.setObjectName("dim")
        row.addWidget(self.sel, 1)
        self.inst = self.button("Install selected", self.install, True)
        self.rem = self.button("Remove selected", self.remove)
        row.addWidget(self.rem)
        row.addWidget(self.inst)
        self.body.addLayout(row)
        self.groups = self.parse(read(APPS_YAML))
        self.cat.addItem("All categories")
        for g, _desc, _pk in self.groups:
            self.cat.addItem(g)
        self.refresh()

    @staticmethod
    def parse(text):
        groups, cur, pkg = [], None, None
        unq = lambda s: s.strip().strip("'\"").replace("''", "'")
        for line in text.splitlines():
            if m := re.match(r"^- name: (.*)", line):
                cur = [unq(m.group(1)), "", []]
                groups.append(cur)
            elif cur and (m := re.match(r"^  description: (.*)", line)):
                cur[1] = unq(m.group(1))
            elif cur and (m := re.match(r"^  - name: (.*)", line)):
                pkg = [unq(m.group(1)), ""]
                cur[2].append(pkg)
            elif pkg and (m := re.match(r"^    description: (.*)", line)):
                pkg[1] = unq(m.group(1))
        return groups

    def refresh(self, *_):
        self.later(installed_packages, self.fill)

    def fill(self, have):
        self.list.blockSignals(True)
        self.list.clear()
        for g, _d, pkgs in self.groups:
            for name, desc in pkgs:
                inst = name in have or name.removesuffix("-bin") in have
                it = QListWidgetItem(f"{desc or name}\n{name}" + ("   ✓ installed" if inst else ""))
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Unchecked)
                it.setData(Qt.ItemDataRole.UserRole, (name, g, inst))
                self.list.addItem(it)
        self.list.blockSignals(False)
        self.filter()
        self.count()

    def filter(self, *_):
        q = self.search.text().lower().strip()
        cat = self.cat.currentText()
        for i in range(self.list.count()):
            it = self.list.item(i)
            name, g, _inst = it.data(Qt.ItemDataRole.UserRole)
            show = (cat == "All categories" or g == cat) and (not q or q in it.text().lower())
            it.setHidden(not show)

    def checked(self):
        return [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())
                if self.list.item(i).checkState() == Qt.CheckState.Checked]

    def count(self, *_):
        c = self.checked()
        new = [n for n, _g, inst in c if not inst]
        old = [n for n, _g, inst in c if inst]
        self.sel.setText(f"{len(c)} selected" if c else "Tick the apps you want.")
        self.inst.setEnabled(bool(new))
        self.rem.setEnabled(bool(old))
        self.inst.setText(f"Install {len(new)}" if new else "Install selected")
        self.rem.setText(f"Remove {len(old)}" if old else "Remove selected")

    def install(self):
        new = [n for n, _g, inst in self.checked() if not inst]
        if new:
            self.root("Installing apps", "apps", "install", *new)

    def remove(self):
        old = [n for n, _g, inst in self.checked() if inst]
        if old and self.ask("Remove apps?", "Remove " + ", ".join(old) + "?"):
            self.root("Removing apps", "apps", "remove", *old)


class GamingPage(Page):
    title = "Gaming"
    subtitle = "Everything for games in one click, plus controllers and Game mode."
    icon = "input-gaming"

    def build(self):
        c, lay = self.card("One-click gaming setup",
                           "Steam with Proton, Proton-GE, Heroic for Epic Games and GOG, Lutris, MangoHud (FPS "
                           "overlay), GameMode and Gamescope, with the 32-bit drivers games need.")
        self.state = QLabel("")
        self.state.setObjectName("dim")
        self.state.setWordWrap(True)
        lay.addWidget(self.state)
        row = QHBoxLayout()
        row.addWidget(self.button("Set up gaming", lambda: self.root("Setting up gaming", "gaming", "setup"), True))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Controllers", "Xbox (Bluetooth, USB dongle and wired), PlayStation 4/5 and "
                           "Switch Pro controllers.")
        self.pads = QLabel("")
        self.pads.setObjectName("dim")
        lay.addWidget(self.pads)
        row = QHBoxLayout()
        row.addWidget(self.button("Set up controllers",
                                  lambda: self.root("Setting up controllers", "gaming", "controllers")))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Fortnite and Easy Anti-Cheat",
                           "Fortnite needs Secure Boot and the anti-cheat kernel. Set up Secure Boot first.")
        row = QHBoxLayout()
        row.addWidget(self.button("Open Secure Boot", lambda: self.hub.show_page("secureboot")))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Tips")
        for t in ("Steam: Settings → Compatibility → turn on Steam Play for all titles.",
                  "Faster games: set launch options to  gamemoderun %command%  (Game mode turns on by itself).",
                  "FPS overlay: use  mangohud gamemoderun %command%"):
            lab = QLabel("•  " + t)
            lab.setWordWrap(True)
            lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lay.addWidget(lab)
        self.body.addWidget(c)
        self.refresh()

    def refresh(self, *_):
        self.later(lambda: sh("kabalos-gaming", "status"), self.show)

    def show(self, out):
        rows = [l.split("\t", 1) for l in out.splitlines() if "\t" in l]
        games = rows[:10]
        pads = rows[10:]
        n = sum(1 for s, _ in games if s == "yes")
        self.state.setText(f"{n} of {len(games)} parts installed." +
                           ("" if n == len(games) else "  Missing: " +
                            ", ".join(d.split(":")[0] for s, d in games if s != "yes")))
        p = sum(1 for s, _ in pads if s == "yes")
        self.pads.setText(f"{p} of {len(pads)} controller drivers installed.")


class PerformancePage(Page):
    title = "Performance"
    subtitle = "Game mode, Lite mode and the battery saver."
    icon = "speedometer"

    def build(self):
        c, lay = self.card("Game mode", "Full CPU speed, with indexing and update checks paused. It also turns on "
                           "by itself while a game runs with GameMode.")
        self.game = QLabel("")
        lay.addWidget(self.game)
        row = QHBoxLayout()
        self.game_btn = self.button("Turn on", self.toggle_game, True)
        row.addWidget(self.game_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Lite mode", "Less RAM and CPU in the background: no KDE Connect, Discover notifier "
                           "or file indexing, lighter desktop effects, and unused printer and network-discovery "
                           "services off. Good for PCs with 8 GB of RAM or less.")
        self.lite = QLabel("")
        lay.addWidget(self.lite)
        row = QHBoxLayout()
        self.lite_btn = self.button("Turn on", self.toggle_lite)
        row.addWidget(self.lite_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Battery saver", "On laptops: power-saver on battery, back to normal when you plug in.")
        self.power = QLabel("")
        lay.addWidget(self.power)
        grid = QGridLayout()
        grid.addWidget(QLabel("Plugged in:"), 0, 0)
        grid.addWidget(QLabel("On battery:"), 1, 0)
        self.ac = QComboBox()
        self.bat = QComboBox()
        for cb in (self.ac, self.bat):
            cb.addItems(["performance", "balanced", "power-saver"])
        grid.addWidget(self.ac, 0, 1)
        grid.addWidget(self.bat, 1, 1)
        grid.setColumnStretch(2, 1)
        lay.addLayout(grid)
        row = QHBoxLayout()
        self.pow_btn = self.button("Turn off", self.toggle_power)
        row.addWidget(self.pow_btn)
        row.addWidget(self.button("Save", self.save_power))
        row.addStretch(1)
        lay.addLayout(row)
        self.power_card = c
        self.body.addWidget(c)
        self.refresh()

    def refresh(self, *_):
        m = keyvals(sh("kabalos-mode", "status"))
        p = keyvals(sh("kabalos-power", "status"))
        self.mode, self.pw = m, p
        on = m.get("game") == "on"
        self.game.setText(("On" if on else "Off") + f"  ·  power profile: {m.get('profile', 'unknown')}")
        self.game_btn.setText("Turn off" if on else "Turn on")
        lon = m.get("lite") == "on"
        self.lite.setText(("On" if lon else "Off") + f"  ·  RAM in use: {m.get('ram_used_mb', '?')} MB")
        self.lite_btn.setText("Turn off" if lon else "Turn on")
        laptop = p.get("laptop") == "yes"
        self.power_card.setVisible(laptop)
        if laptop:
            self.power.setText(("Automatic" if p.get("auto") == "on" else "Off") +
                               f"  ·  {'plugged in' if p.get('plugged_in') == 'yes' else 'on battery'}"
                               f"  ·  now: {p.get('profile', 'unknown')}")
            self.pow_btn.setText("Turn off" if p.get("auto") == "on" else "Turn on")
            self.ac.setCurrentText(p.get("ac", "balanced"))
            self.bat.setCurrentText(p.get("battery", "power-saver"))

    def toggle_game(self):
        state = "off" if self.mode.get("game") == "on" else "on"
        self.user("Game mode " + state, "kabalos-mode", "game", state)

    def toggle_lite(self):
        if self.mode.get("lite") == "on":
            self.user("Lite mode off", "kabalos-mode", "lite", "off")
        else:
            self.user("Lite mode on", "kabalos-mode", "lite", "on")

    def toggle_power(self):
        self.root("Battery saver", "power", "off" if self.pw.get("auto") == "on" else "on")

    def save_power(self):
        self.hub.run_task("Battery saver", "sh", ["-c",
                          f"pkexec {HUB_ROOT} power set ac {self.ac.currentText()} && "
                          f"pkexec {HUB_ROOT} power set battery {self.bat.currentText()}"], self.refresh)


class DriversPage(Page):
    title = "Drivers"
    subtitle = "Graphics drivers for your PC. Kabalos picked the right ones when it was installed."
    icon = "video-display"
    CHOICES = {
        "nvidia-open": ("NVIDIA (open modules)", "Best for GTX 16, RTX 20 and newer."),
        "nvidia-legacy": ("NVIDIA 580 (legacy)", "For GTX 900 and 10 series cards."),
        "nouveau": ("Nouveau", "The open-source NVIDIA driver. Slower in games."),
        "amd": ("AMD Mesa", "Radeon graphics, Vulkan and video decoding."),
        "intel": ("Intel Mesa", "Intel graphics, Vulkan and video decoding."),
        "rocm": ("AMD ROCm", "For AI and compute apps (Blender, Stable Diffusion…)."),
        "cuda": ("NVIDIA CUDA", "For AI and compute apps. Large download (about 5 GB)."),
        "intel-compute": ("Intel compute", "OpenCL and Level Zero for Intel graphics."),
    }

    def build(self):
        self.gpus, gl = self.card("Your graphics")
        self.gpu_lay = gl
        self.body.addWidget(self.gpus)
        row = QHBoxLayout()
        row.addWidget(self.button("Install the recommended drivers",
                                  lambda: self.root("Installing graphics drivers", "drivers", "auto"), True))
        row.addStretch(1)
        self.body.addLayout(row)
        self.opts = QGridLayout()
        self.opts.setSpacing(12)
        self.body.addLayout(self.opts)
        self.refresh()

    def refresh(self, *_):
        self.later(lambda: sh("kabalos-drivers", "status", "--plain"), self.show)

    def show(self, out):
        while self.gpu_lay.count() > 1:
            w = self.gpu_lay.takeAt(1).widget()
            if w:
                w.deleteLater()
        choices, pk = [], ""
        for line in out.splitlines():
            parts = line.split("\t")
            if parts[0] == "gpu" and len(parts) >= 3:
                lab = QLabel(f"{parts[2]}\nDriver in use: {parts[1]}")
                lab.setWordWrap(True)
                self.gpu_lay.addWidget(lab)
            elif parts[0] == "choices" and len(parts) > 1:
                choices = parts[1].split()
            elif parts[0] == "packages" and len(parts) > 1:
                pk = parts[1]
        if pk:
            d = QLabel("Installed: " + pk)
            d.setObjectName("dim")
            d.setWordWrap(True)
            self.gpu_lay.addWidget(d)
        clear(self.opts)
        for i, ch in enumerate(choices or ["amd", "intel", "nvidia-open"]):
            name, desc = self.CHOICES.get(ch, (ch, ""))
            f, lay = self.card(name, desc)
            b = self.button("Install", lambda _=False, c=ch: self.install(c))
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
            self.opts.addWidget(f, i // 2, i % 2)

    def install(self, ch):
        if self.ask("Install driver?", f"Install {self.CHOICES.get(ch, (ch,))[0]}? Restart afterwards."):
            self.root("Installing " + ch, "drivers", "install", ch)


class KernelsPage(Page):
    title = "Kernels"
    subtitle = ("The kernel is the core of the system. You can install several and pick one in the boot "
                "menu; the default starts by itself.")
    icon = "preferences-system"

    def build(self):
        self.grid = QVBoxLayout()
        self.grid.setSpacing(10)
        self.body.addLayout(self.grid)
        self.refresh()

    def refresh(self, *_):
        self.later(lambda: sh("kabalos-kernel", "list", "--plain", timeout=60), self.show)

    def show(self, out):
        clear(self.grid)
        for line in out.splitlines():
            p = line.split("\t")
            if len(p) < 7:
                continue
            name, inst, run, default, avail, ver, desc = p[:7]
            f, lay = self.card(name + ("   (default)" if default == "yes" else ""), desc)
            tags = []
            if run == "yes":
                tags.append("running now")
            tags.append(("installed " if inst == "yes" else "available ") + ver if ver else
                        ("installed" if inst == "yes" else "not available right now"))
            t = QLabel("  ·  ".join(tags))
            t.setObjectName("ok" if inst == "yes" else "dim")
            lay.addWidget(t)
            row = QHBoxLayout()
            if name == "linux-cachyos-eac":
                row.addWidget(self.button("Anti-cheat settings", lambda: self.hub.show_page("secureboot")))
            elif inst == "yes":
                if default != "yes":
                    row.addWidget(self.button("Make default", lambda _=False, n=name:
                                              self.root("Default kernel", "kernel", "default", n)))
                if run != "yes":
                    row.addWidget(self.button("Remove", lambda _=False, n=name: self.remove(n)))
            elif avail == "yes":
                row.addWidget(self.button("Install", lambda _=False, n=name:
                                          self.root("Installing " + n, "kernel", "install", n), True))
            row.addStretch(1)
            lay.addLayout(row)
            self.grid.addWidget(f)

    def remove(self, n):
        if self.ask("Remove kernel?", f"Remove {n}?"):
            self.root("Removing " + n, "kernel", "remove", n)


class SecureBootPage(Page):
    title = "Secure Boot and anti-cheat"
    subtitle = ("Fortnite and other Easy Anti-Cheat games need Secure Boot. Kabalos signs its boot files with "
                "your own keys, so Secure Boot can stay on.")
    icon = "security-high"

    def build(self):
        c, lay = self.card("Status")
        self.state = QLabel("…")
        self.state.setWordWrap(True)
        lay.addWidget(self.state)
        self.next = QLabel("")
        self.next.setObjectName("dim")
        self.next.setWordWrap(True)
        lay.addWidget(self.next)
        self.body.addWidget(c)

        c, lay = self.card("Dual boot with another Linux that uses Secure Boot",
                           "For example CachyOS with its own keys. Kabalos uses the same keys, so you never reset "
                           "the firmware and the other system keeps working.")
        self.found = QVBoxLayout()
        lay.addLayout(self.found)
        row = QHBoxLayout()
        row.addWidget(self.button("Find keys on this PC", self.find, True))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Only Kabalos (or Windows) on this PC",
                           "Make new keys. The firmware must be in Setup Mode first (in the firmware settings: "
                           "“Reset to Setup Mode” or “Clear Secure Boot keys”). Microsoft's keys are added back, "
                           "so Windows keeps working. Don't do this if another Linux uses its own keys.")
        row = QHBoxLayout()
        row.addWidget(self.button("Create keys", self.create))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)

        c, lay = self.card("Sign and anti-cheat")
        row = QHBoxLayout()
        row.addWidget(self.button("Sign boot files again", lambda: self.root("Signing", "secureboot", "sign")))
        row.addWidget(self.button("Set up anti-cheat (Fortnite)",
                                  lambda: self.root("Anti-cheat setup", "anticheat", "setup")))
        row.addStretch(1)
        lay.addLayout(row)
        self.body.addWidget(c)
        self.refresh()

    def refresh(self, *_):
        s = keyvals(sh("kabalos-secureboot", "status", "--plain"))
        if s.get("uefi") != "yes":
            self.state.setText("This PC started in legacy BIOS mode: Secure Boot needs UEFI.")
            self.next.setText("")
            return
        on, keys = s.get("secureboot") == "yes", s.get("keys") == "yes"
        self.state.setText(f"Secure Boot: {'on ✓' if on else 'off'}" +
                           ("   ·   firmware in Setup Mode" if s.get("setupmode") == "yes" else "") +
                           f"   ·   keys: {'yes' if keys else 'not set up'}")
        if on and keys:
            self.next.setText("All set. Updates are signed automatically.")
        elif keys:
            self.next.setText("Next: restart, open the firmware settings (often F2 or Del) and turn Secure Boot on. "
                              "Don't reset or clear the keys.")
        else:
            self.next.setText("Next: find the keys of your other Linux, or create new keys.")

    def find(self):
        clear(self.found)
        lab = QLabel("Looking… (asks for your password)")
        lab.setObjectName("dim")
        self.found.addWidget(lab)

        def go():
            p = subprocess.run(["pkexec", HUB_ROOT, "secureboot", "find-keys"], capture_output=True, text=True)
            return p.stdout

        self.later(go, self.show_found)

    def show_found(self, out):
        clear(self.found)
        rows = [l.split("\t") for l in out.splitlines() if l.startswith("found\t")]
        if not rows:
            lab = QLabel("No Secure Boot keys found on the other partitions of this PC.")
            lab.setObjectName("warn")
            self.found.addWidget(lab)
            return
        for _f, dev, name in rows:
            row = QHBoxLayout()
            row.addWidget(QLabel(f"{name}  ({dev})"), 1)
            row.addWidget(self.button("Use these keys", lambda _=False, d=dev: self.root(
                "Importing Secure Boot keys", "secureboot", "import", d), True))
            self.found.addLayout(row)

    def create(self):
        if self.ask("Create new keys?", "Only do this if no other Linux on this PC uses its own Secure Boot keys. "
                    "Continue?"):
            self.root("Creating Secure Boot keys", "secureboot", "create")


class LookPage(Page):
    title = "Look"
    subtitle = "Kabalos Dark, Kabalos Light, or automatic: light during the day, dark at night."
    icon = "preferences-desktop-theme"

    def build(self):
        row = QHBoxLayout()
        row.setSpacing(14)
        self.cards = {}
        for key, name, desc in (("dark", "Kabalos Dark", "Easy on the eyes, the default."),
                                ("light", "Kabalos Light", "Bright and clean."),
                                ("auto", "Automatic", "Light from 7:00 to 19:00, dark after.")):
            f, lay = self.card(name, desc)
            pic = QLabel()
            img = LNF.format("dark" if key == "auto" else key)
            pm = QPixmap(img)
            if not pm.isNull():
                pic.setPixmap(pm.scaledToWidth(220, Qt.TransformationMode.SmoothTransformation))
            lay.insertWidget(0, pic)
            b = self.button("Use this", lambda _=False, k=key: self.use(k), key == "dark")
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
            self.cards[key] = lay
            row.addWidget(f)
        self.body.addLayout(row)
        self.now = QLabel("")
        self.now.setObjectName("dim")
        self.body.addWidget(self.now)
        self.refresh()

    def refresh(self, *_):
        s = keyvals(sh("kabalos-theme", "status"))
        names = {"dark": "Kabalos Dark", "light": "Kabalos Light", "auto": "Automatic"}
        self.now.setText(f"In use: {names.get(s.get('theme', 'dark'), 'Kabalos Dark')}")

    def use(self, key):
        self.user("Changing the look", "kabalos-theme", key)
        QTimer.singleShot(2500, self.hub.restyle)


class DoctorPage(Page):
    title = "Doctor"
    subtitle = "Checks your system for common problems and fixes them."
    icon = "tools-report-bug"

    def build(self):
        row = QHBoxLayout()
        row.addWidget(self.button("Check again", self.refresh))
        self.fix_all = self.button("Fix everything", lambda: self.root("Fixing problems", "doctor", "--fix"), True)
        row.addWidget(self.fix_all)
        row.addStretch(1)
        self.body.addLayout(row)
        self.list = QVBoxLayout()
        self.list.setSpacing(8)
        self.body.addLayout(self.list)
        self.refresh()

    def refresh(self, *_):
        clear(self.list)
        lab = QLabel("Checking…")
        lab.setObjectName("dim")
        self.list.addWidget(lab)
        self.later(lambda: sh("kabalos-doctor", "--plain", timeout=60), self.show)

    def show(self, out):
        clear(self.list)
        nfix = 0
        icons = {"ok": "✓", "warn": "!", "fail": "✗"}
        for line in out.splitlines():
            p = line.split("|")
            if len(p) < 5:
                continue
            cid, st, title, detail, fx = p[:5]
            f = QFrame()
            f.setObjectName("card")
            row = QHBoxLayout(f)
            row.setContentsMargins(14, 10, 14, 10)
            ic = status_label(icons.get(st, "·"), st)
            ic.setFixedWidth(22)
            row.addWidget(ic)
            t = QLabel(f"<b>{title}</b><br><span>{detail}</span>")
            t.setWordWrap(True)
            row.addWidget(t, 1)
            if st != "ok" and fx == "1":
                nfix += 1
                row.addWidget(self.button("Fix", lambda _=False, c=cid: self.root("Fixing " + c, "doctor", "--fix", c)))
            self.list.addWidget(f)
        self.fix_all.setEnabled(nfix > 0)


PAGES = [
    ("home", "Home", HomePage),
    ("updates", "Updates and undo", UpdatesPage),
    ("apps", "Apps", AppsPage),
    ("gaming", "Gaming", GamingPage),
    ("performance", "Performance", PerformancePage),
    ("drivers", "Drivers", DriversPage),
    ("kernels", "Kernels", KernelsPage),
    ("secureboot", "Secure Boot", SecureBootPage),
    ("look", "Look", LookPage),
    ("doctor", "Doctor", DoctorPage),
]


class Hub(QWidget):
    def __init__(self, start="home"):
        super().__init__()
        self.setWindowTitle("Kabalos Hub")
        self.setWindowIcon(QIcon.fromTheme("kabalos", QIcon("/usr/share/icons/hicolor/256x256/apps/kabalos.png")))
        self.resize(1180, 780)
        self.task = None
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        side = QWidget()
        side.setObjectName("side")
        side.setFixedWidth(240)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 20, 0, 16)
        brand = QHBoxLayout()
        brand.setContentsMargins(20, 0, 16, 12)
        logo = QLabel()
        logo.setStyleSheet("background: transparent;")
        logo.setPixmap(self.windowIcon().pixmap(40, 40))
        brand.addWidget(logo)
        bt = QVBoxLayout()
        b1 = QLabel("Kabalos Hub")
        b1.setObjectName("brand")
        b2 = QLabel(f"version {VERSION}")
        b2.setObjectName("brandsub")
        bt.addWidget(b1)
        bt.addWidget(b2)
        brand.addLayout(bt, 1)
        sl.addLayout(brand)
        self.nav = QListWidget()
        self.nav.setIconSize(QSize(20, 20))
        sl.addWidget(self.nav, 1)
        lay.addWidget(side)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.keys = []
        for key, name, cls in PAGES:
            page = cls(self)
            self.stack.addWidget(page)
            it = QListWidgetItem(QIcon.fromTheme(cls.icon), name)
            self.nav.addItem(it)
            self.keys.append(key)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.show_page(start)

    def show_page(self, key):
        if key in self.keys:
            self.nav.setCurrentRow(self.keys.index(key))

    def run_task(self, title, program, args, on_done=None):
        dlg = TaskDialog(self, title, program, args, lambda ok: on_done(ok) if on_done else None)
        dlg.setStyleSheet(self.styleSheet())
        dlg.exec()

    def restyle(self):
        _c, qss = stylesheet(theme_is_dark())
        QApplication.instance().setStyleSheet(qss)


def main():
    args = sys.argv[1:]
    if "--version" in args:
        print("Kabalos Hub", VERSION)
        return
    app = QApplication(sys.argv)
    app.setApplicationName("Kabalos Hub")
    app.setDesktopFileName("kabalos-hub")
    f = app.font()
    f.setPointSizeF(max(f.pointSizeF(), 10.0))
    app.setFont(f)
    _c, qss = stylesheet(theme_is_dark())
    app.setStyleSheet(qss)
    start = "home"
    for a in args:
        if a.startswith("--page="):
            start = a.split("=", 1)[1]
    hub = Hub(start)
    if os.environ.get("KABALOS_HUB_SHOT"):   # for screenshots: render every page to PNG and quit
        out = os.environ["KABALOS_HUB_SHOT"]
        hub.show()

        def shoot(i=0):
            if i >= len(PAGES):
                app.quit()
                return
            hub.show_page(PAGES[i][0])
            QTimer.singleShot(2500, lambda: (hub.grab().save(f"{out}/{i:02d}-{PAGES[i][0]}.png"), shoot(i + 1)))

        QTimer.singleShot(1500, shoot)
    else:
        hub.show()
        if "--welcome" in args:
            os.makedirs(os.path.expanduser("~/.config/kabalos"), exist_ok=True)
            open(os.path.expanduser("~/.config/kabalos/hub-seen"), "w").close()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
