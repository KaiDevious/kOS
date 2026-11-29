#!/usr/bin/env python3
"""kOS Control Center — the hub for themes, tweaks, and system info."""
import os
import re
import json
import time
import platform
import hashlib
import threading
import subprocess
import urllib.request
from datetime import datetime
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gdk, Gio, GLib  # noqa: E402

APP_ID = "io.github.kaidevious.kOS"
VERSION = "1.4"
SITE = "https://kaidevious.github.io/kOS/"
REPO = "https://github.com/KaiDevious/kOS"
LATEST_URL = SITE + "apt/kos-latest.json"
LOGO_CANDIDATES = [
    "/app/share/kos/logo.png",
    "/usr/share/kos/kos-logo.png",
    "/usr/share/icons/hicolor/256x256/apps/io.github.kaidevious.kOS.png",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png"),
]

# (Display Name, cli key, description, preview CSS class)
THEMES = [
    ("Lamplight", "lamplight", "Warm, lamplit amber glow", "preview-lamplight"),
    ("Liquid Glass", "liquidglass", "Cool frosted translucent gray", "preview-liquidglass"),
    ("Dark", "dark", "Classic deep kOS obsidian", "preview-dark"),
    ("Light", "light", "Crisp daylight kOS studio", "preview-light"),
]
WALLPAPERS = [
    ("Lamplight", "lamplight", "Warm amber horizon", "preview-lamplight"),
    ("Liquid Glass", "liquidglass", "Frosted glass mesh", "preview-liquidglass"),
    ("Dark", "dark", "Deep kOS dark", "preview-dark"),
    ("Light", "light", "Bright kOS light", "preview-light"),
]
ACCENTS = [
    ("Amber", "amber", "217,154,78"),
    ("Slate", "slate", "154,161,173"),
    ("Blue", "blue", "74,134,240"),
    ("Green", "green", "46,204,113"),
    ("Purple", "purple", "155,89,182"),
    ("Red", "red", "231,76,60"),
]

DIAG_COOLDOWN = 300
DIAG_STATE = os.path.expanduser("~/.cache/kos/last-diag")

CUSTOM_CSS = """
.kos-hero {
    background: linear-gradient(135deg, rgba(217, 154, 78, 0.22), rgba(74, 134, 240, 0.16) 55%, rgba(155, 89, 182, 0.14));
    border: 1px solid alpha(@borders, 0.45);
    border-radius: 20px;
    padding: 24px 20px;
}

.kos-spec-pill {
    background-color: alpha(@card_bg_color, 0.85);
    border: 1px solid alpha(@borders, 0.4);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 0.85em;
    font-weight: 600;
}

.kos-theme-card {
    background-color: @card_bg_color;
    border: 2px solid alpha(@borders, 0.35);
    border-radius: 16px;
    padding: 12px;
    transition: all 180ms ease-in-out;
}

.kos-theme-card:hover {
    border-color: alpha(@accent_bg_color, 0.75);
    background-color: alpha(@card_bg_color, 0.95);
}

.kos-theme-card.active-card {
    border-color: @accent_bg_color;
    box-shadow: 0 0 0 1px alpha(@accent_bg_color, 0.35);
}

.kos-preview-box {
    border-radius: 10px;
    min-height: 82px;
    padding: 10px;
    border: 1px solid rgba(255, 255, 255, 0.12);
}

.kos-mini-win {
    border-radius: 6px;
    padding: 6px 8px;
}

/* Theme Swatch Visuals */
.preview-lamplight {
    background: linear-gradient(135deg, #2b1d12 0%, #5c3a1d 55%, #d99a4e 100%);
}
.preview-lamplight .kos-mini-win {
    background: rgba(34, 22, 14, 0.82);
    border: 1px solid rgba(217, 154, 78, 0.45);
    color: #f7e6d0;
}

.preview-liquidglass {
    background: linear-gradient(135deg, #3c434d 0%, #7d8794 55%, #cfd6df 100%);
}
.preview-liquidglass .kos-mini-win {
    background: rgba(255, 255, 255, 0.28);
    border: 1px solid rgba(255, 255, 255, 0.55);
    color: #181c20;
}

.preview-dark {
    background: linear-gradient(135deg, #0f1115 0%, #1d222b 60%, #2c3545 100%);
}
.preview-dark .kos-mini-win {
    background: rgba(22, 25, 32, 0.9);
    border: 1px solid rgba(255, 255, 255, 0.14);
    color: #eef1f5;
}

.preview-light {
    background: linear-gradient(135deg, #dde3ec 0%, #eef2f7 60%, #ffffff 100%);
}
.preview-light .kos-mini-win {
    background: rgba(255, 255, 255, 0.92);
    border: 1px solid rgba(0, 0, 0, 0.12);
    color: #1e2229;
}

.kos-accent-btn {
    border-radius: 14px;
    font-weight: 700;
    border: 2px solid rgba(255, 255, 255, 0.22);
    transition: all 150ms ease;
}
.kos-accent-btn:hover {
    border-color: #ffffff;
}
"""


def _read_file(path):
    try:
        with open(path) as f:
            return f.read()
    except Exception:
        return ""


def get_active_theme():
    return _read_file(os.path.expanduser("~/.cache/kos/theme")).strip().lower()


def read_diag_url():
    for line in _read_file("/etc/kos/config").splitlines():
        line = line.strip()
        if line.startswith("DIAG_URL"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def get_quick_specs():
    """Lightweight hardware badges for the Home hero card."""
    mm = re.search(r"MemTotal:\s*(\d+)", _read_file("/proc/meminfo"))
    ram = f"{round(int(mm.group(1)) / 1048576, 1)} GB RAM" if mm else "RAM —"
    cores = f"{os.cpu_count() or '?'} Cores"
    kern = platform.release().split("-")[0]
    return cores, ram, f"Linux {kern}"


def gather_diag(theme=None):
    d = {}
    d["kOS"] = kos_info()[0] or VERSION
    mid = (_read_file("/etc/machine-id").strip()
           or _read_file("/var/lib/dbus/machine-id").strip())
    d["id"] = hashlib.sha256(mid.encode()).hexdigest()[:12] if mid else "unknown"
    d["kernel"] = platform.release()
    d["arch"] = platform.machine()
    d["desktop"] = os.environ.get("XDG_CURRENT_DESKTOP", "")
    ci = _read_file("/proc/cpuinfo")
    m = re.search(r"model name\s*:\s*(.+)", ci)
    d["cpu"] = (m.group(1).strip() if m else "unknown")
    d["cores"] = str(ci.count("processor") or (os.cpu_count() or ""))
    mm = re.search(r"MemTotal:\s*(\d+)", _read_file("/proc/meminfo"))
    d["ram"] = (str(round(int(mm.group(1)) / 1048576, 1)) + " GB" if mm else "unknown")
    up = _read_file("/proc/uptime").split()
    if up:
        s = int(float(up[0]))
        d["uptime"] = "%dh %dm" % (s // 3600, (s % 3600) // 60)
    try:
        lp = subprocess.check_output(["sh", "-c", "lspci | grep -i vga"],
                                     text=True, stderr=subprocess.DEVNULL).strip()
        d["gpu"] = lp.split(":")[-1].strip() if lp else "unknown"
    except Exception:
        d["gpu"] = "unknown"
    try:
        d["virt"] = subprocess.check_output(["systemd-detect-virt"],
                                            text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        d["virt"] = "unknown"
    d["locale"] = os.environ.get("LANG", "")
    if theme:
        d["theme"] = theme
    d["time"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    return d


def send_diag(url, data, cb):
    def work():
        ok, msg = False, ""
        try:
            lines = "\n".join("%-9s %s" % (k + ":", v) for k, v in data.items())
            payload = json.dumps(
                {"content": "**kOS diagnostics**\n```\n" + lines + "\n```"}).encode()
            req = urllib.request.Request(
                url, data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "kOS"})
            urllib.request.urlopen(req, timeout=10)
            ok = True
        except Exception as e:
            msg = str(e)
        GLib.idle_add(cb, ok, msg)
    threading.Thread(target=work, daemon=True).start()


def _diag_last():
    try:
        return float(_read_file(DIAG_STATE).strip() or 0)
    except Exception:
        return 0.0


def find_logo():
    for p in LOGO_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def run_host(args):
    if os.path.exists("/.flatpak-info"):
        args = ["flatpak-spawn", "--host"] + args
    try:
        subprocess.Popen(args)
        return True
    except Exception:
        return False


def kos_info():
    code, ver = "", ""
    try:
        with open("/usr/share/kos/codename") as f:
            code = f.read().strip()
    except Exception:
        pass
    try:
        ver = subprocess.check_output(
            ["dpkg-query", "-W", "-f=${Version}", "kos-desktop"],
            text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        pass
    return ver, code


def kwrite(cfgfile, group, key, value):
    run_host(["kwriteconfig6", "--file", cfgfile, "--group", group,
              "--key", key, str(value)])


def make_icon_row(title, subtitle, icon_name, widget=None):
    row = Adw.ActionRow(title=title, subtitle=subtitle)
    icon = Gtk.Image.new_from_icon_name(icon_name)
    icon.add_css_class("dim-label")
    row.add_prefix(icon)
    if widget is not None:
        row.add_suffix(widget)
        row.set_activatable_widget(widget)
    return row


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="kOS Control Center")
        self.set_default_size(680, 740)
        self._diag_timer = None
        self._theme_cards = {}

        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.toasts.set_child(root)

        self.stack = Adw.ViewStack()
        header = Adw.HeaderBar()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        about_btn = Gtk.Button(icon_name="help-about-symbolic")
        about_btn.set_tooltip_text("About kOS")
        about_btn.connect("clicked", self._about)
        header.pack_end(about_btn)

        root.append(header)
        root.append(self.stack)

        self.stack.add_titled_with_icon(self._welcome(), "welcome", "Home", "user-home-symbolic")
        self.stack.add_titled_with_icon(self._themes(), "themes", "Themes", "applications-graphics-symbolic")
        self.stack.add_titled_with_icon(self._appearance(), "appearance", "Appearance", "preferences-desktop-wallpaper-symbolic")
        self.stack.add_titled_with_icon(self._tweaks(), "tweaks", "Tweaks", "preferences-system-symbolic")
