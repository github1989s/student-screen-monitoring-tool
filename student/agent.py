"""
Lab Monitor - Student Agent (Windows)
Runs silently on each STUDENT PC. Sends a screenshot + the active window
title to the teacher server and carries out the teacher's commands
(lock screen, message, open website, close browsers, shutdown ...).
"""
import ctypes
import ctypes.wintypes as wt
import io
import json
import os
import queue
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
import base64
import tkinter as tk

import mss
from PIL import Image

VERSION = "1.7"
CREATE_NO_WINDOW = 0x08000000
BROWSERS = ["chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe", "iexplore.exe"]
URL_BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"}

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
# exact Windows function types (important on 64-bit Windows)
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindow.restype = wt.HWND
user32.GetWindow.argtypes = [wt.HWND, wt.UINT]
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
OWN_EXE = "winhostsvc.exe"   # set properly in main(); the real .exe name on student PCs
# never closed by "Close app" - closing these would break Windows
PROTECTED = {"explorer.exe", "winlogon.exe", "csrss.exe", "svchost.exe",
             "lsass.exe", "services.exe", "dwm.exe", "smss.exe", "wininit.exe"}
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
IGNORE_PROCS = {"textinputhost.exe", "shellexperiencehost.exe",
                "searchhost.exe", "startmenuexperiencehost.exe", "lockapp.exe"}


def base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def load_config():
    path = os.path.join(base_dir(), "agent_config.json")
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["server"] = cfg["server"].rstrip("/")
    return cfg


def single_instance():
    # A named mutex makes sure only one agent runs per user session.
    kernel32.CreateMutexW(None, False, "Local\\WinHostSvcMutex")
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        sys.exit(0)


def set_dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def mac_address():
    node = uuid.getnode()
    if (node >> 40) & 1:      # random (not a real MAC)
        return ""
    return ":".join(f"{(node >> s) & 0xff:02x}" for s in range(40, -1, -8))


DISC_REQ = b"LABMON-WHERE?:"
DISC_REP = b"LABMON-HERE:"


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def discover_server(token, port, timeout=2.5, targets=None):
    """Broadcast on the LAN to find the teacher PC's current address. Returns a URL or None.
    Works on any network (school or home) without a fixed IP."""
    req = DISC_REQ + token.encode()
    if targets is None:
        targets = ["255.255.255.255", "127.0.0.1"]
        try:
            ip = local_ip()
            if ip.count(".") == 3:
                targets.append(ip.rsplit(".", 1)[0] + ".255")
        except Exception:
            pass
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    except OSError:
        pass
    s.settimeout(0.5)
    end = time.time() + timeout
    try:
        while time.time() < end:
            for t in targets:
                try:
                    s.sendto(req, (t, port))
                except OSError:
                    pass
            try:
                data, addr = s.recvfrom(1024)
            except socket.timeout:
                continue
            if data.startswith(DISC_REP):
                try:
                    p = int(data[len(DISC_REP):].split(b":")[0])
                except ValueError:
                    p = port
                return f"http://{addr[0]}:{p}"
    finally:
        s.close()
    return None


def server_port(url):
    try:
        return int(url.rsplit(":", 1)[1].split("/")[0])
    except (ValueError, IndexError):
        return 8000


def window_title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def process_name(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    name = ""
    pbuf = ctypes.create_unicode_buffer(520)
    size = wt.DWORD(520)
    if kernel32.QueryFullProcessImageNameW(h, 0, pbuf, ctypes.byref(size)):
        name = pbuf.value.replace("/", "\\").split("\\")[-1]   # "C:\\...\\chrome.exe" -> "chrome.exe"
    kernel32.CloseHandle(h)
    return name


def active_window():
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return "", ""
    return window_title(hwnd), process_name(hwnd)


def is_cloaked(hwnd):
    val = ctypes.c_int(0)
    try:
        ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        return False
    return val.value != 0


def list_apps():
    """All programs that have a normal window open (what the student sees on the taskbar)."""
    apps = []

    def callback(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):   # GW_OWNER
                return True
            if user32.GetWindowLongW(hwnd, -20) & 0x80:                       # WS_EX_TOOLWINDOW
                return True
            title = window_title(hwnd)
            if not title or title == "Program Manager" or is_cloaked(hwnd):
                return True
            proc = process_name(hwnd)
            if proc.lower() in IGNORE_PROCS or proc.lower() == OWN_EXE:
                return True
            apps.append({"proc": proc, "title": title[:150]})
        except Exception:
            pass
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    apps.sort(key=lambda a: (a["proc"].lower(), a["title"].lower()))
    return apps[:60]


# ---------------------------------------------------------------- remote control
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


MOUSE_FLAGS = {  # button -> (down, up)
    "left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040),
}
EXTENDED_VK = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C}
MOD_VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B}


def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _mouse(flags, data=0):
    i = INPUT(type=0)
    i.u.mi = MOUSEINPUT(0, 0, data & 0xFFFFFFFF, flags, 0, 0)
    return i


def _key(vk=0, scan=0, flags=0):
    if vk in EXTENDED_VK:
        flags |= 0x0001
    i = INPUT(type=1)
    i.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return i


def virtual_screen():
    return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
            max(1, user32.GetSystemMetrics(78)), max(1, user32.GetSystemMetrics(79)))


def cursor_fraction():
    pt = wt.POINT()
    if not user32.GetCursorPos(ctypes.byref(pt)):
        return "", ""
    x, y, w, h = virtual_screen()
    return f"{(pt.x - x) / w:.4f}", f"{(pt.y - y) / h:.4f}"


def do_input(arg):
    """Mouse / keyboard actions sent by the teacher."""
    ev = json.loads(arg)
    t = ev.get("t")
    if "x" in ev and "y" in ev:
        x, y, w, h = virtual_screen()
        fx = min(max(float(ev["x"]), 0.0), 1.0)
        fy = min(max(float(ev["y"]), 0.0), 1.0)
        user32.SetCursorPos(int(x + fx * (w - 1)), int(y + fy * (h - 1)))
    if t in ("down", "up", "click"):
        down, up = MOUSE_FLAGS.get(ev.get("b", "left"), MOUSE_FLAGS["left"])
        if t == "down":
            _send(_mouse(down))
        elif t == "up":
            _send(_mouse(up))
        else:
            _send(_mouse(down), _mouse(up))
    elif t == "scroll":
        _send(_mouse(0x0800, -120 * int(ev.get("d", 1))))
    elif t == "text":
        seq = []
        data = str(ev.get("s", ""))[:500].encode("utf-16-le")
        for k in range(0, len(data), 2):
            code = int.from_bytes(data[k:k + 2], "little")
            seq += [_key(0, code, 0x0004), _key(0, code, 0x0004 | 0x0002)]
        if seq:
            _send(*seq)
    elif t == "key":
        vk = int(ev.get("vk", 0))
        mods = [MOD_VK[m] for m in ev.get("mods", []) if m in MOD_VK]
        if not vk and not mods:
            return
        seq = [_key(m) for m in mods]
        if vk:
            seq += [_key(vk), _key(vk, 0, 0x0002)]
        seq += [_key(m, 0, 0x0002) for m in reversed(mods)]
        _send(*seq)


def grab_screen(sct, max_width):
    shot = sct.grab(sct.monitors[0])          # all monitors
    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    if img.width > max_width:
        img = img.resize((max_width, int(img.height * max_width / img.width)), Image.BILINEAR)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=55)
    return out.getvalue()


def run_quiet(args):
    subprocess.Popen(args, creationflags=CREATE_NO_WINDOW,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- web address reader
class UrlReader:
    """Reads the address bar of the browser in front (Chrome, Edge, Firefox, Brave ...)
    using Windows UI Automation - works in Incognito / InPrivate windows too."""

    def __init__(self):
        self.ok = False
        self.latest = ("", "")      # (window title, url)

    def run(self):
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitialize()
            comtypes.client.GetModule("UIAutomationCore.dll")
            from comtypes.gen.UIAutomationClient import CUIAutomation, IUIAutomation
            uia = comtypes.client.CreateObject(CUIAutomation, interface=IUIAutomation)
            edit_cond = uia.CreatePropertyCondition(30003, 50004)            # ControlType = Edit
            ff_cond = uia.CreatePropertyCondition(30011, "urlbar-input")      # Firefox address bar
            self.ok = True
        except Exception:
            return
        while True:
            try:
                hwnd = user32.GetForegroundWindow()
                proc = process_name(hwnd).lower() if hwnd else ""
                title = window_title(hwnd) if hwnd else ""
                url = ""
                if proc in URL_BROWSERS:
                    root = uia.ElementFromHandle(hwnd)
                    edit = root.FindFirst(4, ff_cond) if proc == "firefox.exe" else None
                    if not edit:
                        edit = root.FindFirst(4, edit_cond)
                    if edit:
                        url = str(edit.GetCurrentPropertyValue(30045) or "")   # Value
                self.latest = (title, url[:500])
            except Exception:
                self.latest = ("", "")
            time.sleep(0.7)


# ---------------------------------------------------------------- website blocker (runs as SYSTEM)
HOSTS_FILE = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "drivers", "etc", "hosts")
STATE_DIR = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Microsoft", "Windows", "WinHostSvc")
CHROMIUM = {  # policy key -> name of the "private window" setting
    r"SOFTWARE\Policies\Google\Chrome": "IncognitoModeAvailability",
    r"SOFTWARE\Policies\Microsoft\Edge": "InPrivateModeAvailability",
    r"SOFTWARE\Policies\BraveSoftware\Brave": "IncognitoModeAvailability",
}
FIREFOX = r"SOFTWARE\Policies\Mozilla\Firefox"
EMPTY_POLICY = {"domains": [], "block_incognito": False, "safe_search": False, "family_dns": False,
                "internet_mode": "normal", "allowed_sites": [], "usb_mode": "allow",
                "block_taskmgr": False, "block_regedit": False, "block_uninstall": False}
USBSTOR = r"SYSTEM\CurrentControlSet\Services\USBSTOR"
REMOVABLE = r"SOFTWARE\Policies\Microsoft\Windows\RemovableStorageDevices"
REMOVABLE_DISKS = REMOVABLE + r"\{53f5630d-b6bf-11d0-94f2-00a0c91efb8b}"
POL = r"Software\Microsoft\Windows\CurrentVersion\Policies"


def _reg_set(path, name, value, root=None):
    """value: int (DWORD), str (REG_SZ) or None (delete)."""
    import winreg
    root = winreg.HKEY_LOCAL_MACHINE if root is None else root
    if value is None:
        try:
            with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
        except OSError:
            pass
        return
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as k:
        if isinstance(value, int):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, value)
        else:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def _reg_list(path, values, root=None):
    import winreg
    root = winreg.HKEY_LOCAL_MACHINE if root is None else root
    try:
        winreg.DeleteKey(root, path)
    except OSError:
        pass
    if values:
        with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as k:
            for i, v in enumerate(values, 1):
                winreg.SetValueEx(k, str(i), 0, winreg.REG_SZ, v)


def apply_hosts(domains):
    try:
        with open(HOSTS_FILE, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    text = re.sub(r"\n*# LabMonitor BEGIN.*?# LabMonitor END\n?", "\n", text, flags=re.S).rstrip("\n") + "\n"
    lines = []
    for d in domains:
        for h in sorted({d, "www." + d, "m." + d}):
            lines.append(f"0.0.0.0 {h}")
    if lines:
        text += ("\n# LabMonitor BEGIN - managed by Lab Monitor, do not edit\n"
                 + "\n".join(lines) + "\n# LabMonitor END\n")
    with open(HOSTS_FILE, "w", encoding="ascii", errors="ignore") as f:
        f.write(text)


def apply_browser_policies(p):
    mode = p.get("internet_mode", "normal")
    domains = ["*"] if mode in ("allowlist", "off") else p["domains"]
    allowed = p.get("allowed_sites", []) if mode == "allowlist" else []
    active = bool(domains) or p["block_incognito"] or p["safe_search"]
    for key, private_name in CHROMIUM.items():
        _reg_list(key + r"\URLBlocklist", domains)
        _reg_list(key + r"\URLAllowlist", allowed)
        _reg_set(key, private_name, 1 if p["block_incognito"] else None)
        _reg_set(key, "DnsOverHttpsMode", "off" if active else None)   # so the hosts file can't be bypassed
        _reg_set(key, "ForceGoogleSafeSearch", 1 if p["safe_search"] else None)
        _reg_set(key, "ForceYouTubeRestrict", 1 if p["safe_search"] else None)
    _reg_set(r"SOFTWARE\Policies\Microsoft\Edge", "ForceBingSafeSearch", 2 if p["safe_search"] else None)
    if domains == ["*"]:
        ff = ["<all_urls>"]
    else:
        ff = []
        for d in domains:
            ff += [f"*://{d}/*", f"*://*.{d}/*"]
    ff_ok = []
    for d in allowed:
        ff_ok += [f"*://{d}/*", f"*://*.{d}/*"]
    _reg_list(FIREFOX + r"\WebsiteFilter\Block", ff)
    _reg_list(FIREFOX + r"\WebsiteFilter\Exceptions", ff_ok)
    _reg_set(FIREFOX, "DisablePrivateBrowsing", 1 if p["block_incognito"] else None)
    _reg_set(FIREFOX + r"\DNSOverHTTPS", "Enabled", 0 if active else None)
    _reg_set(FIREFOX + r"\DNSOverHTTPS", "Locked", 1 if active else None)


def apply_device_policies(p):
    """USB pen drives (machine-wide)."""
    usb = p.get("usb_mode", "allow")
    _reg_set(USBSTOR, "Start", 4 if usb == "block" else 3)          # 4 = USB storage driver disabled
    _reg_set(REMOVABLE, "Deny_All", 1 if usb == "block" else None)   # also covers phones / card readers
    _reg_set(REMOVABLE_DISKS, "Deny_Write", 1 if usb == "readonly" else None)


def user_sids():
    """SIDs of real users whose registry hive is loaded (the logged-in student), plus the default profile."""
    import winreg
    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_USERS, "") as hu:
            i = 0
            while True:
                try:
                    sid = winreg.EnumKey(hu, i)
                except OSError:
                    break
                i += 1
                if (sid.startswith("S-1-5-21-") and not sid.endswith("_Classes")) or sid == ".DEFAULT":
                    out.append(sid)
    except OSError:
        pass
    return out


def apply_user_policies(p):
    """Task Manager, Registry Editor and 'uninstall programs' - written into each student's own
    registry (HKEY_USERS) so the restrictions actually apply to the logged-in student."""
    import winreg
    taskmgr = 1 if p.get("block_taskmgr") else None
    regedit = 1 if p.get("block_regedit") else None
    uninst = 1 if p.get("block_uninstall") else None
    pages = "hide:appsfeatures;optionalfeatures;defaultapps" if p.get("block_uninstall") else None
    for sid in user_sids():
        base = sid + "\\" + POL
        _reg_set(base + r"\System", "DisableTaskMgr", taskmgr, root=winreg.HKEY_USERS)
        _reg_set(base + r"\System", "DisableRegistryTools", regedit, root=winreg.HKEY_USERS)
        _reg_set(base + r"\Uninstall", "NoRemovePrograms", uninst, root=winreg.HKEY_USERS)
        _reg_set(base + r"\Explorer", "SettingsPageVisibility", pages, root=winreg.HKEY_USERS)


def apply_family_dns(on):
    ps = ("Get-NetAdapter -Physical | Where-Object Status -eq 'Up' | "
          + ("Set-DnsClientServerAddress -ServerAddresses ('1.1.1.3','1.0.0.3')" if on
             else "Set-DnsClientServerAddress -ResetServerAddresses"))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                   creationflags=CREATE_NO_WINDOW, timeout=60,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def apply_policy(policy, previous):
    apply_hosts(policy["domains"])
    apply_browser_policies(policy)
    apply_device_policies(policy)
    apply_user_policies(policy)
    if policy["family_dns"] != (previous or EMPTY_POLICY)["family_dns"]:
        apply_family_dns(policy["family_dns"])
    subprocess.run(["ipconfig", "/flushdns"], creationflags=CREATE_NO_WINDOW,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def blocker_loop(cfg):
    """Runs as SYSTEM (scheduled task). Every 20 s asks the teacher PC for the
    block list and applies it. If the teacher PC is off, the last list stays active."""
    kernel32.CreateMutexW(None, False, "Global\\WinHostSvcGuard")
    if kernel32.GetLastError() == 183:
        return
    os.makedirs(STATE_DIR, exist_ok=True)
    state_file = os.path.join(STATE_DIR, "applied.json")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    disc_port = server_port(cfg.get("server", ""))
    fails = 0
    while True:
        try:
            req = urllib.request.Request(f"{cfg['server']}/api/agent/blocklist",
                                         headers={"X-Token": cfg["token"]})
            with opener.open(req, timeout=10) as resp:
                data = json.load(resp)
            fails = 0
            policy = {k: data.get(k, v) for k, v in EMPTY_POLICY.items()}
            ok = lambda d: isinstance(d, str) and re.fullmatch(r"[a-z0-9.\-]+", d)
            policy["domains"] = sorted({d for d in policy["domains"] if ok(d)})
            policy["allowed_sites"] = sorted({d for d in policy["allowed_sites"] if ok(d)})
            if policy["internet_mode"] not in ("normal", "allowlist", "off"):
                policy["internet_mode"] = "normal"
            if policy["usb_mode"] not in ("allow", "readonly", "block"):
                policy["usb_mode"] = "allow"
            for k in ("block_taskmgr", "block_regedit", "block_uninstall"):
                policy[k] = bool(policy.get(k))
            try:
                with open(state_file, encoding="utf-8") as f:
                    previous = json.load(f)
            except Exception:
                previous = None
            if policy != previous:
                apply_policy(policy, previous)
                with open(state_file, "w", encoding="utf-8") as f:
                    json.dump(policy, f)
        except Exception:
            fails += 1
            if fails >= 2:
                found = discover_server(cfg["token"], disc_port)
                if found:
                    cfg["server"] = found
                    fails = 0
        time.sleep(20)


def remove_all_blocks():
    previous = None
    try:
        with open(os.path.join(STATE_DIR, "applied.json"), encoding="utf-8") as f:
            previous = json.load(f)
    except Exception:
        pass
    apply_policy(dict(EMPTY_POLICY), previous)
    try:
        os.remove(os.path.join(STATE_DIR, "applied.json"))
    except OSError:
        pass


class Agent:
    def __init__(self, cfg):
        self.cfg = cfg
        self.host = socket.gethostname()
        self.user = os.environ.get("USERNAME", "")
        self.mac = mac_address()
        self.commands = queue.Queue()
        self.locked = False
        # Ignore Windows proxy settings: the teacher PC is on the local network.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.fails = 0
        self.disc_port = server_port(cfg.get("server", ""))
        self.fast_running = False
        self.urls = UrlReader()
        # teacher screen sharing (projector mode)
        self.share_want = False
        self.share_fetching = False
        self.share_win = None
        self.share_label = None
        self.share_photo = None
        self.share_data = None       # latest frame as base64 PNG
        self.share_ver = 0
        self.share_shown = -1

        self.root = tk.Tk()
        self.root.withdraw()
        self.lock_win = None
        self.lock_label = None

    # ---------------- network thread
    def network_loop(self):
        sct = mss.mss()
        interval, max_width = 3, 960
        last_apps, last_apps_sent = None, 0
        while True:
            started = time.time()
            try:
                try:
                    img = grab_screen(sct, max_width)
                except Exception:
                    img = b""   # e.g. Ctrl+Alt+Del / UAC screen
                    sct = mss.mss()
                title, proc = active_window()
                cx, cy = cursor_fraction()
                url, pending = "", "0"
                if proc.lower() in URL_BROWSERS and self.urls.ok:
                    t, u = self.urls.latest
                    if t == title:
                        url = u
                    else:
                        pending = "1"     # address not read yet - log it on the next report
                params = urllib.parse.urlencode({
                    "host": self.host, "user": self.user, "mac": self.mac, "cx": cx, "cy": cy, "url": url, "pending": pending,
                    "title": title, "proc": proc, "locked": "1" if self.locked else "0",
                    "v": VERSION,
                })
                headers = {"Content-Type": "image/jpeg", "X-Token": self.cfg["token"]}
                try:
                    apps = json.dumps(list_apps(), ensure_ascii=True)
                except Exception:
                    apps = None
                # send the program list when it changes (and every 30 s anyway)
                if apps is not None and (apps != last_apps or time.time() - last_apps_sent > 30):
                    headers["X-Apps"] = urllib.parse.quote(apps)
                req = urllib.request.Request(
                    f"{self.cfg['server']}/api/agent/report?{params}", data=img, method="POST",
                    headers=headers)
                with self.opener.open(req, timeout=10) as resp:
                    data = json.load(resp)
                self.fails = 0
                if "X-Apps" in headers:
                    last_apps, last_apps_sent = apps, time.time()
                interval = float(data.get("interval", interval))
                max_width = int(data.get("max_width", max_width))
                for c in data.get("commands", []):
                    self.dispatch(c)
                if data.get("control") and not self.fast_running:
                    self.fast_running = True
                    threading.Thread(target=self.fast_loop, daemon=True).start()
                self.share_want = bool(data.get("share"))
                if self.share_want and not self.share_fetching:
                    self.share_fetching = True
                    threading.Thread(target=self.share_loop, daemon=True).start()
            except Exception:
                interval = 5   # teacher PC off or unreachable, try again later
                self.fails += 1
                if self.fails >= 2:     # address may be stale (new network) - find it again
                    found = discover_server(self.cfg["token"], self.disc_port)
                    if found:
                        self.cfg["server"] = found
                        self.fails = 0
            time.sleep(max(0.2, interval - (time.time() - started)))

    def dispatch(self, c):
        if c.get("cmd") == "input":          # mouse/keyboard: do it right away
            try:
                do_input(c.get("arg", "{}"))
            except Exception:
                pass
        else:
            self.commands.put(c)

    def fast_loop(self):
        """While the teacher is controlling this PC, wait for commands continuously (no delay)."""
        try:
            while True:
                req = urllib.request.Request(
                    f"{self.cfg['server']}/api/agent/wait?" + urllib.parse.urlencode({"host": self.host}),
                    headers={"X-Token": self.cfg["token"]})
                with self.opener.open(req, timeout=20) as resp:
                    data = json.load(resp)
                for c in data.get("commands", []):
                    self.dispatch(c)
                if not data.get("control"):
                    break
        except Exception:
            pass
        finally:
            self.fast_running = False

    def share_loop(self):
        """Downloads the teacher's screen and keeps the newest frame ready for the UI thread."""
        try:
            while self.share_want:
                try:
                    _, _, w, h = virtual_screen()
                    req = urllib.request.Request(
                        f"{self.cfg['server']}/api/teacher_screen.jpg?" +
                        urllib.parse.urlencode({"host": self.host}),
                        headers={"X-Token": self.cfg["token"]})
                    with self.opener.open(req, timeout=10) as resp:
                        jpg = resp.read()
                    img = Image.open(io.BytesIO(jpg)).convert("RGB")
                    img.thumbnail((max(640, w), max(480, h)), Image.BILINEAR)
                    out = io.BytesIO()
                    img.save(out, "PNG")
                    self.share_data = base64.b64encode(out.getvalue()).decode("ascii")
                    self.share_ver += 1
                except Exception:
                    pass
                time.sleep(0.6)
        finally:
            self.share_fetching = False

    def update_share(self):
        """Runs on the UI thread: shows / updates / hides the teacher-screen window."""
        if self.share_want:
            if not self.share_win:
                _, _, w, h = virtual_screen()
                win = tk.Toplevel(self.root)
                win.overrideredirect(True)
                win.geometry(f"{w}x{h}+0+0")
                win.configure(bg="black", cursor="none")
                win.attributes("-topmost", True)
                win.protocol("WM_DELETE_WINDOW", lambda: None)
                for seq in ("<Alt-F4>", "<Escape>"):
                    win.bind(seq, lambda e: "break")
                self.share_label = tk.Label(win, bg="black", fg="white",
                                            text="Teacher's screen...", font=("Segoe UI", 24))
                self.share_label.pack(expand=True, fill="both")
                self.share_win = win
                self.share_shown = -1
            if self.share_data is not None and self.share_ver != self.share_shown:
                self.share_shown = self.share_ver
                try:
                    self.share_photo = tk.PhotoImage(data=self.share_data)
                    self.share_label.config(image=self.share_photo, text="")
                except Exception:
                    pass
            try:
                self.share_win.lift()
                self.share_win.attributes("-topmost", True)
            except tk.TclError:
                pass
        elif self.share_win:
            try:
                self.share_win.destroy()
            except tk.TclError:
                pass
            self.share_win = self.share_label = self.share_photo = None

    # ---------------- UI thread (tkinter must run on the main thread)
    def poll_commands(self):
        try:
            while True:
                c = self.commands.get_nowait()
                try:
                    self.execute(c.get("cmd"), c.get("arg", ""))
                except Exception:
                    pass
        except queue.Empty:
            pass
        try:
            self.update_share()
        except Exception:
            pass
        self.root.after(100, self.poll_commands)

    def execute(self, cmd, arg):
        if cmd == "lock":
            self.lock(arg or "Eyes on the teacher, please 👀")
        elif cmd == "unlock":
            self.unlock()
        elif cmd == "message":
            threading.Thread(target=user32.MessageBoxW, daemon=True,
                             args=(None, arg, "Message from Teacher",
                                   0x40 | 0x1000 | 0x10000 | 0x40000)).start()
        elif cmd == "open_url":
            url = arg.strip()
            if not re.match(r"^https?://", url, re.I):
                url = "https://" + url
            os.startfile(url)
        elif cmd == "run":
            os.startfile(arg.strip())
        elif cmd == "close_browsers":
            for exe in BROWSERS:
                run_quiet(["taskkill", "/F", "/IM", exe])
        elif cmd == "kill_app":
            name = arg.strip()
            if not name.lower().endswith(".exe"):
                name += ".exe"
            if re.fullmatch(r"[\w .\-]+\.exe", name) and name.lower() not in PROTECTED and name.lower() != OWN_EXE:
                run_quiet(["taskkill", "/F", "/IM", name])
        elif cmd == "logoff":
            run_quiet(["shutdown", "/l"])
        elif cmd == "restart":
            run_quiet(["shutdown", "/r", "/t", "0"])
        elif cmd == "shutdown":
            run_quiet(["shutdown", "/s", "/t", "0"])

    def lock(self, text):
        if self.lock_win:
            self.lock_label.config(text=text)
            return
        x, y = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)   # virtual screen
        w, h = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.configure(bg="#0f172a", cursor="none")
        win.attributes("-topmost", True)
        win.protocol("WM_DELETE_WINDOW", lambda: None)
        for seq in ("<Alt-F4>", "<Escape>", "<Alt-Tab>"):
            win.bind(seq, lambda e: "break")
        tk.Label(win, text="🔒", fg="white", bg="#0f172a",
                 font=("Segoe UI Emoji", 72)).place(relx=0.5, rely=0.38, anchor="center")
        self.lock_label = tk.Label(win, text=text, fg="white", bg="#0f172a",
                                   font=("Segoe UI", 34, "bold"), wraplength=int(w * 0.8))
        self.lock_label.place(relx=0.5, rely=0.55, anchor="center")
        tk.Label(win, text="This computer has been locked by the teacher.", fg="#94a3b8",
                 bg="#0f172a", font=("Segoe UI", 16)).place(relx=0.5, rely=0.66, anchor="center")
        self.lock_win = win
        self.locked = True
        self.keep_on_top()

    def keep_on_top(self):
        if not self.lock_win:
            return
        try:
            self.lock_win.lift()
            self.lock_win.attributes("-topmost", True)
            self.lock_win.focus_force()
        except tk.TclError:
            pass
        self.root.after(250, self.keep_on_top)

    def unlock(self):
        if self.lock_win:
            self.lock_win.destroy()
        self.lock_win = None
        self.locked = False

    def run(self):
        threading.Thread(target=self.urls.run, daemon=True).start()
        threading.Thread(target=self.network_loop, daemon=True).start()
        self.root.after(200, self.poll_commands)
        self.root.mainloop()


def main():
    if "--unblock" in sys.argv:          # used by the uninstaller
        remove_all_blocks()
        return
    if "--blocker" in sys.argv:          # scheduled task running as SYSTEM
        try:
            blocker_loop(load_config())
        except Exception:
            pass
        return
    global OWN_EXE
    if getattr(sys, "frozen", False):
        OWN_EXE = os.path.basename(sys.executable).lower()
    single_instance()
    set_dpi_aware()
    try:
        cfg = load_config()
    except Exception as e:
        user32.MessageBoxW(None, f"Lab Monitor: cannot read agent_config.json\n\n{e}",
                           "Lab Monitor Agent", 0x10)
        return
    Agent(cfg).run()


if __name__ == "__main__":
    main()
