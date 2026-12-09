"""
Lab Monitor - Teacher Server
Run this on the TEACHER PC. Student agents send their screens here and
you watch them all from the dashboard in your web browser.

History is saved as plain text in  logs\\YYYY-MM-DD\\
    ALL-COMPUTERS.txt   - everything from every PC, in time order
    <PC-NAME>.txt       - one file per student PC
    activity.csv        - same data for Excel
"""
import csv
import io
import json
import zipfile
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from collections import deque
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, Response, abort, jsonify, request, send_file, send_from_directory

# ---------------------------------------------------------------- paths
if getattr(sys, "frozen", False):          # running as .exe (PyInstaller)
    BASE_DIR = os.path.dirname(sys.executable)
    STATIC_DIR = os.path.join(sys._MEIPASS, "static")
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    STATIC_DIR = os.path.join(BASE_DIR, "static")

CONFIG_FILE = os.path.join(BASE_DIR, "server_config.json")
KNOWN_FILE = os.path.join(BASE_DIR, "known_computers.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")
AGENT_CONFIG_OUT = os.path.join(BASE_DIR, "agent_config.json")

COMMAND_TTL = 30          # seconds; old commands are dropped (e.g. PC was off)
ALLOWED_COMMANDS = {
    "lock", "unlock", "message", "open_url", "close_browsers",
    "kill_app", "logoff", "restart", "shutdown", "wake", "run", "input",
}
COMMAND_NAMES = {
    "lock": "Locked screen", "unlock": "Unlocked screen", "message": "Sent message",
    "open_url": "Opened website", "close_browsers": "Closed all browsers",
    "kill_app": "Closed program", "logoff": "Logged off", "restart": "Restarted",
    "shutdown": "Shut down", "wake": "Powered on", "run": "Started program",
}
BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe",
            "iexplore.exe", "vivaldi.exe", "browser.exe", "ucbrowser.exe"}
CATEGORIES = {
    "Social media": ["facebook.com", "fb.com", "messenger.com", "instagram.com", "twitter.com", "x.com",
                     "snapchat.com", "tiktok.com", "reddit.com", "pinterest.com", "tumblr.com", "discord.com",
                     "discord.gg", "telegram.org", "web.telegram.org", "whatsapp.com", "threads.net",
                     "sharechat.com", "quora.com", "omegle.com", "ome.tv", "chatroulette.com"],
    "Games": ["poki.com", "crazygames.com", "miniclip.com", "friv.com", "y8.com", "kizi.com",
              "coolmathgames.com", "roblox.com", "epicgames.com", "steampowered.com", "steamcommunity.com",
              "agame.com", "armorgames.com", "kongregate.com", "addictinggames.com", "gamepix.com",
              "silvergames.com", "1001games.com", "itch.io", "krunker.io", "slither.io", "agar.io",
              "shellshock.io", "now.gg", "games.lol", "freegames.com", "gameforge.com", "battle.net"],
    "Video / streaming": ["youtube.com", "youtu.be", "netflix.com", "hotstar.com", "primevideo.com",
                          "mxplayer.in", "jiocinema.com", "zee5.com", "sonyliv.com", "twitch.tv",
                          "dailymotion.com", "spotify.com", "gaana.com", "jiosaavn.com"],
    "Adult": ["pornhub.com", "xvideos.com", "xnxx.com", "xhamster.com", "redtube.com", "youporn.com",
              "spankbang.com", "onlyfans.com", "chaturbate.com", "stripchat.com", "brazzers.com",
              "tube8.com", "eporner.com", "beeg.com", "porn.com", "xxx.com", "youjizz.com",
              "motherless.com", "rule34.xxx", "nhentai.net", "hentaihaven.xxx", "livejasmin.com",
              "bongacams.com", "camsoda.com", "xvideos2.com", "pornpics.com", "txxx.com"],
}
APP_PRESETS = {
    "Game launchers": ["steam.exe", "epicgameslauncher.exe", "robloxplayerbeta.exe", "minecraftlauncher.exe",
                       "minecraft.windows.exe", "riotclientservices.exe", "battle.net.exe",
                       "origin.exe", "eadesktop.exe", "ubisoftconnect.exe", "gog galaxy.exe", "bluestacks.exe",
                       "hd-player.exe", "valorant.exe", "fortniteclient-win64-shipping.exe"],
    "Chat apps": ["whatsapp.exe", "telegram.exe", "discord.exe", "signal.exe", "snapchat.exe"],
    "Media / torrent": ["vlc.exe", "spotify.exe", "utorrent.exe", "bittorrent.exe", "qbittorrent.exe"],
}
SCHED_ACTIONS = {"lock": "Lock screens", "shutdown": "Shut down", "restart": "Restart",
                 "logoff": "Log off", "close_browsers": "Close browsers", "message": "Send message"}
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SECOND_LEVEL = {"co", "com", "net", "org", "ac", "gov", "edu", "nic", "res", "gen", "firm", "ind", "ltd"}
PRIVATE_WORDS = ("incognito", "inprivate", "private browsing", "private window")

DEFAULT_CONFIG = {
    "port": 8000,
    "admin_user": "teacher",
    "admin_password": "lab@123",
    "agent_token": "",               # generated on first run
    "interval_seconds": 3,           # how often each student PC sends a screenshot
    "thumb_width": 960,              # screenshot width for the grid view
    "offline_after_seconds": 12,
    "alert_keywords": [
        "youtube", "instagram", "facebook", "netflix", "game", "poki",
        "miniclip", "whatsapp", "telegram", "hotstar", "primevideo",
        "spotify", "tiktok", "snapchat", "reddit", "chatgpt",
        "incognito", "inprivate", "private browsing",
    ],
    "blocked_sites": [],
    "block_incognito": False,
    "safe_search": False,
    "family_dns": False,
    "schedule_enabled": True,
    "schedule": [],
    "internet_mode": "normal",       # normal | allowlist | off
    "allowed_sites": [],
    "usb_mode": "allow",             # allow | readonly | block
    "block_taskmgr": False,
    "block_regedit": False,
    "block_uninstall": False,
    "blocked_apps": [],
    "auto_screenshots": True,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, encoding="utf-8") as f:
            cfg.update(json.load(f))
    if not cfg.get("agent_token"):
        cfg["agent_token"] = secrets.token_urlsafe(18)
    save_config(cfg)
    return cfg


def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


CFG = load_config()
app = Flask(__name__, static_folder=None)
state_lock = threading.Lock()
cond = threading.Condition(state_lock)   # wakes up agents waiting for commands
file_lock = threading.Lock()
clients = {}                       # hostname -> dict
activity = deque(maxlen=8000)      # recent events for the dashboard
sites = {}                         # base domain -> info about visits (since server start)
SCHED = {"key": "", "text": "", "name": "", "until": "", "fired": set()}   # timetable state
SHARE = {"on": False, "all": True, "hosts": set(), "jpg": None, "thread": False}   # teacher screen sharing


# ---------------------------------------------------------------- helpers
def new_client(host, mac="", ip=""):
    return {
        "host": host, "user": "", "ip": ip, "mac": mac, "title": "", "proc": "",
        "last_seen": 0.0, "img": None, "img_ver": 0, "locked": False,
        "want_locked": False, "lock_text": "", "queue": [], "viewed_until": 0.0,
        "alert": False, "version": "", "apps": [], "app_procs": None, "online": False,
        "control_until": 0.0, "cx": None, "cy": None, "domain": "", "last_key": None,
        "last_shot": 0.0,
    }


def load_known():
    if not os.path.exists(KNOWN_FILE):
        return
    try:
        with open(KNOWN_FILE, encoding="utf-8") as f:
            for item in json.load(f):
                clients[item["host"]] = new_client(item["host"], item.get("mac", ""), item.get("ip", ""))
    except Exception as e:
        print("Could not read", KNOWN_FILE, e)


def save_known():
    with state_lock:
        data = [{"host": c["host"], "mac": c["mac"], "ip": c["ip"]} for c in clients.values()]
    with file_lock:
        with open(KNOWN_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def is_alert(*texts):
    text = " ".join(texts).lower()
    return any(k.strip().lower() in text for k in CFG["alert_keywords"] if k.strip())


def is_private(title):
    t = title.lower()
    return any(w in t for w in PRIVATE_WORDS)


def url_domain(url):
    """'https://www.poki.com/en/g/x' -> 'poki.com' ... returns '' for non-websites."""
    u = (url or "").strip().lower()
    if not u or " " in u or u.startswith(("chrome:", "edge:", "about:", "file:", "brave:", "opera:",
                                           "vivaldi:", "moz-extension:", "chrome-extension:", "view-source:")):
        return ""
    if "://" not in u:
        u = "http://" + u
    try:
        host = urllib.parse.urlsplit(u).hostname or ""
    except ValueError:
        return ""
    if host.startswith("www."):
        host = host[4:]
    if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z0-9-]{2,}", host) or re.fullmatch(r"[\d.]+", host):
        return ""
    return host


def base_domain(d):
    parts = d.split(".")
    if len(parts) >= 3 and parts[-2] in SECOND_LEVEL and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def clean_domain(text):
    return url_domain(str(text).strip().split()[0] if str(text).strip() else "")


def is_blocked(d):
    return bool(d) and any(d == b or d.endswith("." + b) for b in CFG["blocked_sites"])


def app_blocked(proc, title):
    """Entry ending in .exe = exact program name; other words = part of program name or window title."""
    p, t = (proc or "").lower(), (title or "").lower()
    if not p or p in ("explorer.exe", "labagent.exe"):
        return ""
    for e in CFG["blocked_apps"]:
        if e.endswith(".exe"):
            if p == e:
                return e
        elif e in p or (e in t and p not in BROWSERS):
            return e
    return ""


def save_screenshot(c, reason):
    """Saves the current screen of a PC as a JPG in logs/<date>/screenshots/. Returns the file name."""
    if not c.get("img"):
        return ""
    now = datetime.now()
    folder = os.path.join(LOG_DIR, now.strftime("%Y-%m-%d"), "screenshots")
    os.makedirs(folder, exist_ok=True)
    name = f"{safe_name(c['host'])}_{now:%H-%M-%S}_{re.sub(r'[^A-Za-z0-9]+', '-', reason)[:30]}.jpg"
    with open(os.path.join(folder, name), "wb") as f:
        f.write(c["img"])
    return name


def safe_name(host):
    return re.sub(r"[^\w.\-]", "_", host) or "unknown"


def make_event(host, user, kind, proc="", title="", alert=False):
    """kind: ONLINE OFFLINE BROWSER PRIVATE BLOCKED USING OPENED CLOSED RUNNING TEACHER"""
    now = datetime.now()
    return {"time": now.strftime("%Y-%m-%d %H:%M:%S"), "ts": time.time(), "host": host,
            "user": user, "kind": kind, "proc": proc, "title": title, "alert": bool(alert)}


def write_events(events):
    """Save events to the in-memory list, the plain text files and the CSV file."""
    if not events:
        return
    with file_lock:
        for e in events:
            activity.append(e)
            day_dir = os.path.join(LOG_DIR, e["time"][:10])
            os.makedirs(day_dir, exist_ok=True)
            line = (f"[{e['time'][11:]}] {e['host']:<14} {e['user'][:14]:<14} {e['kind']:<8} "
                    f"{e['proc'][:22]:<22} {e['title']}")
            if e["alert"]:
                line += "    <<< ALERT"
            targets = ["ALL-COMPUTERS.txt"]
            if e["host"] not in ("TEACHER", "TIMETABLE"):
                targets.append(safe_name(e["host"]) + ".txt")
            for name in targets:
                with open(os.path.join(day_dir, name), "a", encoding="utf-8-sig") as f:
                    f.write(line + "\n")
            csv_path = os.path.join(day_dir, "activity.csv")
            new = not os.path.exists(csv_path)
            with open(csv_path, "a", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["time", "computer", "user", "event", "program", "details", "alert"])
                w.writerow([e["time"], e["host"], e["user"], e["kind"], e["proc"], e["title"],
                            "YES" if e["alert"] else ""])


def same(a, b):
    return secrets.compare_digest((a or "").encode(), (b or "").encode())


def require_admin(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth = request.authorization
        if not auth or not (same(auth.username, CFG["admin_user"]) and same(auth.password, CFG["admin_password"])):
            return Response("Login required", 401, {"WWW-Authenticate": 'Basic realm="Lab Monitor"'})
        return f(*args, **kwargs)
    return wrapper


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def send_wake(mac, ip):
    mac_hex = re.sub(r"[^0-9a-fA-F]", "", mac)
    if len(mac_hex) != 12:
        return False
    packet = b"\xff" * 6 + bytes.fromhex(mac_hex) * 16
    targets = {"255.255.255.255"}
    if ip and ip.count(".") == 3:
        targets.add(ip.rsplit(".", 1)[0] + ".255")
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    for t in targets:
        for port in (7, 9):
            try:
                s.sendto(packet, (t, port))
            except OSError:
                pass
    s.close()
    return True


def parse_apps(raw):
    try:
        data = json.loads(urllib.parse.unquote(raw))
    except Exception:
        return None
    if not isinstance(data, list):
        return None
    apps = []
    for a in data[:60]:
        if isinstance(a, dict):
            apps.append({"proc": str(a.get("proc", ""))[:100], "title": str(a.get("title", ""))[:150]})
    return apps


def _synthetic_frame(text):
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return None
    img = Image.new("RGB", (1280, 720), (15, 23, 42))
    d = ImageDraw.Draw(img)
    d.text((40, 40), text, fill=(226, 232, 240))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=70)
    return out.getvalue()


def capture_loop():
    """Grabs the teacher PC's screen while sharing is on and keeps the latest JPEG in SHARE['jpg']."""
    sct = None
    try:
        import mss
        sct = mss.mss()
    except Exception:
        sct = None
    while SHARE["on"]:
        jpg = None
        try:
            if sct is not None:
                from PIL import Image
                mons = sct.monitors
                mon = mons[1] if len(mons) > 1 else mons[0]
                shot = sct.grab(mon)
                img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                if img.width > 1366:
                    img = img.resize((1366, int(img.height * 1366 / img.width)))
                out = io.BytesIO()
                img.save(out, "JPEG", quality=60)
                jpg = out.getvalue()
        except Exception:
            jpg = None
        SHARE["jpg"] = jpg or _synthetic_frame(
            "Teacher screen sharing is ON.\n(No screen capture on this PC - install 'mss' and 'pillow'.)")
        time.sleep(0.5)
    SHARE["thread"] = False


def discovery_responder():
    """Answers student PCs' "where is the teacher?" broadcasts so they find us on any network
    (school or home) without a fixed IP. Listens on the same port (UDP)."""
    req = b"LABMON-WHERE?:" + CFG["agent_token"].encode()
    reply = b"LABMON-HERE:" + str(CFG["port"]).encode()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    except OSError:
        pass
    try:
        s.bind(("", CFG["port"]))
    except OSError as e:
        print("Discovery listener could not start:", e)
        return
    while True:
        try:
            data, addr = s.recvfrom(1024)
            if data == req:
                s.sendto(reply, addr)
        except Exception:
            continue


def offline_watcher():
    """Writes an OFFLINE line when a PC stops reporting (shut down, unplugged, agent closed)."""
    while True:
        time.sleep(4)
        now, events = time.time(), []
        with state_lock:
            for c in clients.values():
                if c["online"] and now - c["last_seen"] > CFG["offline_after_seconds"]:
                    c["online"] = False
                    c["app_procs"] = None
                    events.append(make_event(c["host"], c["user"], "OFFLINE", "",
                                             "Computer stopped reporting (shut down / disconnected)"))
        write_events(events)


# ---------------------------------------------------------------- timetable
def _hm_minus(hm, minutes):
    return (datetime.strptime(hm, "%H:%M") - timedelta(minutes=minutes)).strftime("%H:%M")


def queue_all(cmd, arg, now):
    for c in clients.values():
        c["queue"].append({"cmd": cmd, "arg": arg, "ts": now})


def scheduler():
    """Checks the timetable every 5 seconds and locks / unlocks / shuts down PCs."""
    while True:
        time.sleep(5)
        try:
            events = []
            dt = datetime.now()
            hm, today, wd, now = dt.strftime("%H:%M"), dt.strftime("%Y-%m-%d"), dt.weekday(), time.time()
            rules = [r for r in CFG["schedule"] if CFG["schedule_enabled"] and r.get("enabled", True)
                     and wd in r["days"]]
            locks = [r for r in rules if r["action"] == "lock" and r["start"] <= hm < r["end"]]
            key = (today + "|" + ",".join(sorted(r["id"] for r in locks))) if locks else ""
            with state_lock:
                if key != SCHED["key"]:
                    if key:
                        first = locks[0]
                        until = max(r["end"] for r in locks)
                        text = first.get("text") or f"{first['name']} - screens unlock at {until}"
                        SCHED.update(key=key, text=text, name=first["name"], until=until)
                        queue_all("lock", text, now)
                        events.append(make_event("TIMETABLE", "", "SCHEDULE", "",
                                                 f"Locked all screens: {first['name']} (until {until})"))
                    else:
                        name = SCHED["name"]
                        SCHED.update(key="", text="", name="", until="")
                        for c in clients.values():
                            if not c["want_locked"]:
                                c["queue"].append({"cmd": "unlock", "arg": "", "ts": now})
                        events.append(make_event("TIMETABLE", "", "SCHEDULE", "", f"Unlocked all screens: {name} ended"))
                for r in rules:
                    if r["action"] == "lock":
                        continue
                    if r.get("warn") and r["action"] in ("shutdown", "restart", "logoff"):
                        tag = (today, r["id"], "warn")
                        if hm == _hm_minus(r["start"], r["warn"]) and tag not in SCHED["fired"]:
                            SCHED["fired"].add(tag)
                            word = {"shutdown": "shut down", "restart": "restart", "logoff": "log off"}[r["action"]]
                            queue_all("message", f"This computer will {word} in {r['warn']} minute(s) "
                                                 f"({r['name']}). Please save your work now.", now)
                            events.append(make_event("TIMETABLE", "", "SCHEDULE", "",
                                                     f"Warning sent: {r['name']} in {r['warn']} min"))
                    tag = (today, r["id"], "run")
                    if hm == r["start"] and tag not in SCHED["fired"]:
                        SCHED["fired"].add(tag)
                        queue_all(r["action"], r.get("text", ""), now)
                        events.append(make_event("TIMETABLE", "", "SCHEDULE", "",
                                                 f"{SCHED_ACTIONS[r['action']]} all PCs: {r['name']}"))
                SCHED["fired"] = {t for t in SCHED["fired"] if t[0] == today}
                cond.notify_all()
            write_events(events)
        except Exception as e:
            print("Timetable error:", e)


def next_schedule_event():
    if not CFG["schedule_enabled"]:
        return ""
    dt = datetime.now()
    best = None
    for r in CFG["schedule"]:
        if not r.get("enabled", True):
            continue
        for add in range(0, 8):
            day = dt + timedelta(days=add)
            if day.weekday() not in r["days"]:
                continue
            h, m = map(int, r["start"].split(":"))
            when = day.replace(hour=h, minute=m, second=0, microsecond=0)
            if when > dt:
                if not best or when < best[0]:
                    best = (when, r)
                break
    if not best:
        return ""
    when, r = best
    label = "today" if when.date() == dt.date() else DAY_NAMES[when.weekday()]
    extra = f"-{r['end']}" if r["action"] == "lock" else ""
    return f"{label} {r['start']}{extra}  -  {SCHED_ACTIONS[r['action']]}: {r['name']}"


def clean_rule(d):
    action = d.get("action")
    if action not in SCHED_ACTIONS:
        abort(400, "bad action")

    def tm(x):
        x = str(x or "")
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x):
            abort(400, "bad time")
        return x
    days = sorted({int(x) for x in d.get("days", []) if str(x).isdigit() and 0 <= int(x) <= 6})
    if not days:
        abort(400, "no days")
    try:
        warn = min(max(int(d.get("warn") or 0), 0), 60)
    except ValueError:
        warn = 0
    r = {"id": secrets.token_hex(4), "name": (str(d.get("name") or "").strip() or SCHED_ACTIONS[action])[:60],
         "action": action, "days": days, "start": tm(d.get("start")), "enabled": True,
         "text": str(d.get("text") or "")[:300], "warn": warn}
    if action == "lock":
        r["end"] = tm(d.get("end"))
        if r["end"] <= r["start"]:
            abort(400, "end must be after start")
    if action == "message" and not r["text"]:
        abort(400, "message text needed")
    return r


# ---------------------------------------------------------------- agent API
@app.route("/api/agent/report", methods=["POST"])
def agent_report():
    if not same(request.headers.get("X-Token"), CFG["agent_token"]):
        abort(403)
    a = request.args
    host = (a.get("host") or "").strip()[:64]
    if not host:
        abort(400)
    now = time.time()
    events = []
    apps = parse_apps(request.headers["X-Apps"]) if "X-Apps" in request.headers else None
    with state_lock:
        c = clients.get(host)
        is_new = c is None
        if is_new:
            c = clients[host] = new_client(host)
        mac = a.get("mac", "")[:17]
        known_changed = is_new or (mac and mac != c["mac"]) or c["ip"] != request.remote_addr
        user = a.get("user", "")[:64]
        c.update(user=user, ip=request.remote_addr, last_seen=now,
                 locked=a.get("locked") == "1", version=a.get("v", ""))
        if mac:
            c["mac"] = mac
        try:
            c["cx"], c["cy"] = float(a.get("cx")), float(a.get("cy"))
        except (TypeError, ValueError):
            c["cx"] = c["cy"] = None
        if not c["online"]:
            c["online"] = True
            events.append(make_event(host, user, "ONLINE", "", f"Computer connected (IP {request.remote_addr})"))

        # --- what the student is looking at right now
        title, proc = a.get("title", "")[:300], a.get("proc", "")[:100]
        domain = url_domain(a.get("url", ""))
        pending = a.get("pending") == "1"
        blocked = is_blocked(domain)
        c["title"], c["proc"], c["domain"] = title, proc, domain
        c["alert"] = (is_alert(title, proc, domain) or blocked) and not c["locked"]
        key = (proc, title, domain)
        if key != c["last_key"] and not pending and (title or proc):
            c["last_key"] = key
            if proc.lower() in BROWSERS:
                kind = "BLOCKED" if blocked else "PRIVATE" if is_private(title) else "BROWSER"
            else:
                kind = "USING"
            detail = title + (f"   [{domain}]" if domain else "")
            events.append(make_event(host, user, kind, proc, detail, c["alert"]))
            if domain:
                b = base_domain(domain)
                info = sites.setdefault(b, {"domain": b, "first": now, "visits": 0, "pcs": set(),
                                            "title": "", "last": now, "full": domain})
                info.update(last=now, title=title, full=domain)
                info["visits"] += 1
                info["pcs"].add(host)

        # --- programs opened / closed
        if apps is not None:
            c["apps"] = apps
            procs = {x["proc"] for x in apps if x["proc"]}
            if c["app_procs"] is None:
                if procs:
                    events.append(make_event(host, user, "RUNNING", "", ", ".join(sorted(procs, key=str.lower))))
            else:
                for p in sorted(procs - c["app_procs"], key=str.lower):
                    t = next((x["title"] for x in apps if x["proc"] == p), "")
                    events.append(make_event(host, user, "OPENED", p, t, is_alert(p, t)))
                for p in sorted(c["app_procs"] - procs, key=str.lower):
                    events.append(make_event(host, user, "CLOSED", p, ""))
            c["app_procs"] = procs

        body = request.get_data()
        if body:
            c["img"] = body
            c["img_ver"] += 1

        # --- blocked programs: close them automatically
        to_kill = set()
        check = list(c["apps"]) if apps is not None else []
        check.append({"proc": proc, "title": title})
        for x in check:
            hit = app_blocked(x["proc"], x["title"])
            if hit and x["proc"]:
                to_kill.add(x["proc"])
        for p in sorted(to_kill):
            c["queue"].append({"cmd": "kill_app", "arg": p, "ts": now})
            if now - c.get(f"killed_{p}", 0) > 30:
                c[f"killed_{p}"] = now
                events.append(make_event(host, user, "BLOCKED", p, "Blocked program closed automatically", True))

        # --- evidence: save a screenshot when something bad happens (max once a minute per PC)
        if CFG["auto_screenshots"] and c["img"] and now - c["last_shot"] > 60 and \
                any(e["alert"] for e in events if e["host"] == host):
            c["last_shot"] = now
            reason = next(e["kind"] for e in events if e["alert"])
            shot = save_screenshot(c, reason)
            if shot:
                events.append(make_event(host, user, "PHOTO", "", f"Screenshot saved: screenshots/{shot}"))
        cmds = [x for x in c["queue"] if now - x["ts"] < COMMAND_TTL]
        c["queue"] = []
        # keep a PC locked even if it restarts or the agent restarts
        sched_on = bool(SCHED["key"]) and c.get("sched_skip") != SCHED["key"]
        if (c["want_locked"] or sched_on) and not c["locked"] and not any(x["cmd"] in ("lock", "unlock") for x in cmds):
            cmds.append({"cmd": "lock", "arg": c["lock_text"] if c["want_locked"] else SCHED["text"], "ts": now})
        viewing = c["viewed_until"] > now
        control = c["control_until"] > now
        share = SHARE["on"] and (SHARE["all"] or host in SHARE["hosts"])
    write_events(events)
    if known_changed:
        save_known()
    return jsonify(
        commands=[{"cmd": x["cmd"], "arg": x["arg"]} for x in cmds],
        interval=0.3 if control else 1 if viewing else CFG["interval_seconds"],
        max_width=1600 if viewing else CFG["thumb_width"],
        control=control, share=share,
    )


@app.route("/api/agent/wait")
def agent_wait():
    """Long-poll used while the teacher is controlling a PC: returns as soon as a command is queued."""
    if not same(request.headers.get("X-Token"), CFG["agent_token"]):
        abort(403)
    host = request.args.get("host", "")
    with cond:
        c = clients.get(host)
        if not c:
            return jsonify(commands=[], control=False)
        cond.wait_for(lambda: c["queue"] or c["control_until"] < time.time(), timeout=10)
        now = time.time()
        cmds = [{"cmd": x["cmd"], "arg": x["arg"]} for x in c["queue"] if now - x["ts"] < COMMAND_TTL]
        c["queue"] = []
        control = c["control_until"] > now
        share = SHARE["on"] and (SHARE["all"] or host in SHARE["hosts"])
    return jsonify(commands=cmds, control=control, share=share)


# ---------------------------------------------------------------- dashboard API
@app.route("/")
@require_admin
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/api/clients")
@require_admin
def api_clients():
    now = time.time()
    viewing = request.args.get("viewing")
    control = request.args.get("control") == "1"
    out, events = [], []
    with state_lock:
        if viewing in clients:
            v = clients[viewing]
            v["viewed_until"] = now + 6
            if control:
                if v["control_until"] < now:
                    events.append(make_event("TEACHER", CFG["admin_user"], "TEACHER", "",
                                             f"Remote control started -> {viewing}"))
                v["control_until"] = now + 4
        for c in clients.values():
            online = now - c["last_seen"] < CFG["offline_after_seconds"]
            item = {
                "host": c["host"], "user": c["user"], "ip": c["ip"], "mac": c["mac"],
                "title": c["title"], "proc": c["proc"], "online": online,
                "locked": c["locked"], "want_locked": c["want_locked"],
                "alert": c["alert"] and online, "img_ver": c["img_ver"] if c["img"] else 0,
                "last_seen": c["last_seen"], "app_count": len(c["apps"]) if online else 0,
                "domain": c["domain"] if online else "",
            }
            if c["host"] == viewing:
                item["apps"] = c["apps"] if online else []
                item["cx"], item["cy"] = c["cx"], c["cy"]
            out.append(item)
    write_events(events)
    out.sort(key=lambda x: natural_key(x["host"]))
    return jsonify(clients=out, server_time=now)


@app.route("/api/screen/<host>.jpg")
@require_admin
def api_screen(host):
    with state_lock:
        c = clients.get(host)
        img = c["img"] if c else None
    if not img:
        abort(404)
    return Response(img, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


@app.route("/api/command", methods=["POST"])
@require_admin
def api_command():
    data = request.get_json(force=True, silent=True) or {}
    cmd, arg = data.get("cmd"), str(data.get("arg", ""))[:1000]
    hosts = data.get("hosts") or []
    if cmd not in ALLOWED_COMMANDS:
        abort(400)
    now, done = time.time(), []
    with state_lock:
        targets = [clients[h] for h in hosts if h in clients]
        for c in targets:
            if cmd == "wake":
                if send_wake(c["mac"], c["ip"]):
                    done.append(c["host"])
                continue
            if cmd == "lock":
                c["want_locked"], c["lock_text"] = True, arg
            elif cmd in ("unlock", "logoff", "restart", "shutdown"):
                c["want_locked"] = False
                if cmd == "unlock" and SCHED["key"]:
                    c["sched_skip"] = SCHED["key"]
            if cmd in ("lock", "unlock"):
                c["queue"] = [x for x in c["queue"] if x["cmd"] not in ("lock", "unlock")]
            c["queue"].append({"cmd": cmd, "arg": arg, "ts": now})
            done.append(c["host"])
        cond.notify_all()
    if done and cmd != "input":
        detail = COMMAND_NAMES[cmd] + (f' "{arg}"' if arg else "") + " -> " + ", ".join(done)
        write_events([make_event("TEACHER", CFG["admin_user"], "TEACHER", "", detail)])
    return jsonify(ok=True, count=len(done))


@app.route("/api/forget", methods=["POST"])
@require_admin
def api_forget():
    host = (request.get_json(force=True, silent=True) or {}).get("host")
    with state_lock:
        clients.pop(host, None)
    save_known()
    return jsonify(ok=True)


@app.route("/api/log")
@require_admin
def api_log():
    host = request.args.get("host")
    with file_lock:
        items = list(activity)
    if host:
        items = [x for x in items if x["host"] == host]
    items = items[-1500:]
    items.reverse()
    return jsonify(log=items)


def day_param():
    day = request.args.get("date") or datetime.now().strftime("%Y-%m-%d")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        abort(400)
    return day


@app.route("/api/logfile")
@require_admin
def api_logfile():
    """Shows a plain text history file in the browser (?host=PC-NAME for one PC)."""
    day = day_param()
    host = request.args.get("host")
    name = (safe_name(host) + ".txt") if host else "ALL-COMPUTERS.txt"
    path = os.path.join(LOG_DIR, day, name)
    if not os.path.exists(path):
        return Response(f"No history yet for {host or 'any computer'} on {day}.", mimetype="text/plain")
    with file_lock:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    header = f"LAB MONITOR HISTORY - {host or 'ALL COMPUTERS'} - {day}\nSaved in: {path}\n\n"
    return Response(header + text, mimetype="text/plain; charset=utf-8")


@app.route("/api/log.csv")
@require_admin
def api_log_csv():
    day = day_param()
    path = os.path.join(LOG_DIR, day, "activity.csv")
    if not os.path.exists(path):
        abort(404)
    return send_file(path, as_attachment=True, download_name=f"lab-activity-{day}.csv")


@app.route("/api/open_logs", methods=["POST"])
@require_admin
def api_open_logs():
    """Opens the logs folder in Windows Explorer on the teacher PC."""
    os.makedirs(LOG_DIR, exist_ok=True)
    if hasattr(os, "startfile") and request.remote_addr in ("127.0.0.1", "::1"):
        os.startfile(LOG_DIR)
        return jsonify(ok=True, path=LOG_DIR)
    return jsonify(ok=False, path=LOG_DIR)


@app.route("/api/agent/blocklist")
def agent_blocklist():
    """Asked every 20 s by the blocker task on each student PC."""
    if not same(request.headers.get("X-Token"), CFG["agent_token"]):
        abort(403)
    return jsonify(domains=sorted(CFG["blocked_sites"]), block_incognito=CFG["block_incognito"],
                   safe_search=CFG["safe_search"], family_dns=CFG["family_dns"],
                   internet_mode=CFG["internet_mode"], allowed_sites=sorted(CFG["allowed_sites"]),
                   usb_mode=CFG["usb_mode"], block_taskmgr=CFG["block_taskmgr"],
                   block_regedit=CFG["block_regedit"], block_uninstall=CFG["block_uninstall"])


@app.route("/api/blocking", methods=["GET", "POST"])
@require_admin
def api_blocking():
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        details = []
        with state_lock:
            current = set(CFG["blocked_sites"])
            added = {d for d in (clean_domain(x) for x in data.get("add", [])) if d} - current
            removed = {clean_domain(x) for x in data.get("remove", [])} & current
            CFG["blocked_sites"] = sorted((current | added) - removed)
            for k in ("block_incognito", "safe_search", "family_dns"):
                if k in data.get("options", {}):
                    CFG[k] = bool(data["options"][k])
                    details.append(f"{k} = {'ON' if CFG[k] else 'OFF'}")
            if data.get("internet_mode") in ("normal", "allowlist", "off"):
                CFG["internet_mode"] = data["internet_mode"]
                details.append(f"Internet mode = {CFG['internet_mode']}")
            allow = set(CFG["allowed_sites"])
            a_add = {d for d in (clean_domain(x) for x in data.get("allow_add", [])) if d} - allow
            a_rem = {clean_domain(x) for x in data.get("allow_remove", [])} & allow
            if a_add or a_rem:
                CFG["allowed_sites"] = sorted((allow | a_add) - a_rem)
                if a_add:
                    details.append("Allowed: " + ", ".join(sorted(a_add)))
                if a_rem:
                    details.append("Removed from allowed: " + ", ".join(sorted(a_rem)))
            save_config(CFG)
        if added:
            details.append("Blocked: " + ", ".join(sorted(added)))
        if removed:
            details.append("Unblocked: " + ", ".join(sorted(removed)))
        if details:
            write_events([make_event("TEACHER", CFG["admin_user"], "TEACHER", "", "; ".join(details))])
    return jsonify(blocked=CFG["blocked_sites"], categories=CATEGORIES,
                   options={k: CFG[k] for k in ("block_incognito", "safe_search", "family_dns")},
                   internet_mode=CFG["internet_mode"], allowed=CFG["allowed_sites"])


@app.route("/api/controls", methods=["GET", "POST"])
@require_admin
def api_controls():
    """USB pen drives, Task Manager, blocked programs, automatic screenshots."""
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        details = []
        with state_lock:
            if data.get("usb_mode") in ("allow", "readonly", "block"):
                CFG["usb_mode"] = data["usb_mode"]
                details.append(f"USB pen drives = {CFG['usb_mode']}")
            for k in ("block_taskmgr", "block_regedit", "block_uninstall", "auto_screenshots"):
                if k in data:
                    CFG[k] = bool(data[k])
                    details.append(f"{k} = {'ON' if CFG[k] else 'OFF'}")
            apps_now = set(CFG["blocked_apps"])
            clean = lambda x: re.sub(r"[^\w .\-]", "", str(x)).strip().lower()[:60]
            add = {a for a in (clean(x) for x in data.get("add_apps", [])) if len(a) >= 3} - apps_now
            rem = {clean(x) for x in data.get("remove_apps", [])} & apps_now
            if add or rem:
                CFG["blocked_apps"] = sorted((apps_now | add) - rem)
                if add:
                    details.append("Blocked programs: " + ", ".join(sorted(add)))
                if rem:
                    details.append("Unblocked programs: " + ", ".join(sorted(rem)))
            save_config(CFG)
        if details:
            write_events([make_event("TEACHER", CFG["admin_user"], "TEACHER", "", "; ".join(details))])
    return jsonify(usb_mode=CFG["usb_mode"], block_taskmgr=CFG["block_taskmgr"],
                   block_regedit=CFG["block_regedit"], block_uninstall=CFG["block_uninstall"],
                   auto_screenshots=CFG["auto_screenshots"], blocked_apps=CFG["blocked_apps"],
                   presets=APP_PRESETS)


@app.route("/api/teacher_screen.jpg")
def teacher_screen():
    auth = request.authorization
    ok_admin = auth and same(auth.username, CFG["admin_user"]) and same(auth.password, CFG["admin_password"])
    if not (ok_admin or same(request.headers.get("X-Token"), CFG["agent_token"])):
        abort(403)
    if not SHARE["jpg"]:
        abort(404)
    return Response(SHARE["jpg"], mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


@app.route("/api/share", methods=["GET", "POST"])
@require_admin
def api_share():
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        with cond:
            if "on" in data:
                SHARE["on"] = bool(data["on"])
            hosts = data.get("hosts")
            if hosts is not None:
                SHARE["hosts"] = {str(h) for h in hosts}
                SHARE["all"] = not SHARE["hosts"]
            if SHARE["on"] and not SHARE["thread"]:
                SHARE["thread"] = True
                threading.Thread(target=capture_loop, daemon=True).start()
            if not SHARE["on"]:
                SHARE["jpg"] = None
            cond.notify_all()
        who = "all PCs" if SHARE["all"] else ", ".join(sorted(SHARE["hosts"]))
        write_events([make_event("TEACHER", CFG["admin_user"], "TEACHER", "",
                                 f"Screen sharing {'started -> ' + who if SHARE['on'] else 'stopped'}")])
    return jsonify(on=SHARE["on"], all=SHARE["all"], hosts=sorted(SHARE["hosts"]))


@app.route("/api/snapshot", methods=["POST"])
@require_admin
def api_snapshot():
    host = (request.get_json(force=True, silent=True) or {}).get("host")
    with state_lock:
        c = clients.get(host)
        name = save_screenshot(c, "teacher") if c else ""
        user = c["user"] if c else ""
    if not name:
        return jsonify(ok=False)
    write_events([make_event(host, user, "PHOTO", "", f"Screenshot saved: screenshots/{name}")])
    return jsonify(ok=True, name=name)


@app.route("/api/shots")
@require_admin
def api_shots():
    """Simple gallery page of saved screenshots for one day."""
    day = day_param()
    folder = os.path.join(LOG_DIR, day, "screenshots")
    files = sorted(os.listdir(folder), reverse=True) if os.path.isdir(folder) else []
    host = request.args.get("host")
    if host:
        files = [f for f in files if f.startswith(safe_name(host) + "_")]
    cards = "".join(
        f'<figure><a href="/api/shot/{day}/{f}" target="_blank"><img loading="lazy" src="/api/shot/{day}/{f}"></a>'
        f'<figcaption>{f[:-4].replace("_", " &middot; ", 2)}</figcaption></figure>' for f in files)
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Screenshots {day}</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>
body{{font:14px 'Segoe UI',system-ui,sans-serif;margin:0;padding:16px;background:#f4f6fa;color:#1c2333}}
h1{{font-size:18px}} .g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}}
figure{{margin:0;background:#fff;border-radius:10px;overflow:hidden;border:1px solid #e3e7ef}}
img{{width:100%;display:block;aspect-ratio:16/9;object-fit:cover;background:#000}}
figcaption{{padding:6px 10px;font-size:12px;color:#555}}</style></head><body>
<h1>📸 Screenshots &ndash; {day} ({len(files)})</h1>
<form>Day: <input type="date" name="date" value="{day}" onchange="this.form.submit()"></form><br>
<div class="g">{cards or '<p>No screenshots saved on this day.</p>'}</div>
<p style="color:#888">Saved in {folder}</p></body></html>"""
    return Response(html, mimetype="text/html")


@app.route("/api/shot/<day>/<name>")
@require_admin
def api_shot(day, name):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or not re.fullmatch(r"[\w.\-]+\.jpg", name):
        abort(404)
    path = os.path.join(LOG_DIR, day, "screenshots", name)
    if not os.path.exists(path):
        abort(404)
    return send_file(path, mimetype="image/jpeg")


@app.route("/api/sites")
@require_admin
def api_sites():
    with state_lock:
        out = [{"domain": i["domain"], "full": i["full"], "title": i["title"], "visits": i["visits"],
                "pcs": sorted(i["pcs"], key=natural_key), "first": i["first"], "last": i["last"],
                "blocked": is_blocked(i["domain"]) or is_blocked(i["full"])} for i in sites.values()]
    out.sort(key=lambda x: -x["last"])
    return jsonify(sites=out, now=time.time())


@app.route("/api/schedule", methods=["GET", "POST"])
@require_admin
def api_schedule():
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        detail = ""
        with state_lock:
            if "enabled" in data:
                CFG["schedule_enabled"] = bool(data["enabled"])
                detail = "Timetable " + ("ON" if CFG["schedule_enabled"] else "OFF")
            if data.get("add"):
                r = clean_rule(data["add"])
                same_rule = lambda x: all(x.get(k) == r.get(k) for k in ("action", "start", "end", "days"))
                if not any(same_rule(x) for x in CFG["schedule"]):
                    CFG["schedule"].append(r)
                    detail = f"Timetable rule added: {r['name']}"
            if data.get("remove"):
                CFG["schedule"] = [r for r in CFG["schedule"] if r["id"] != data["remove"]]
                detail = "Timetable rule removed"
            if data.get("toggle"):
                for r in CFG["schedule"]:
                    if r["id"] == data["toggle"]:
                        r["enabled"] = not r.get("enabled", True)
                        detail = f"Timetable rule {r['name']} {'ON' if r['enabled'] else 'OFF'}"
            CFG["schedule"].sort(key=lambda r: (r["start"], r["name"]))
            save_config(CFG)
        if detail:
            write_events([make_event("TEACHER", CFG["admin_user"], "TEACHER", "", detail)])
    return jsonify(enabled=CFG["schedule_enabled"], rules=CFG["schedule"], actions=SCHED_ACTIONS,
                   active={"name": SCHED["name"], "until": SCHED["until"]} if SCHED["key"] else None,
                   next=next_schedule_event(), clock=datetime.now().strftime("%a %H:%M"))


def _ping(ip, alive):
    if os.name == "nt":
        cmd = ["ping", "-n", "1", "-w", "700", ip]
        flags = 0x08000000   # no console window
    else:
        cmd = ["ping", "-c", "1", "-W", "1", ip]
        flags = 0
    try:
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=flags, timeout=3)
        if r.returncode == 0:
            alive.append(ip)
    except Exception:
        pass


def _rname(ip):
    try:
        return socket.gethostbyaddr(ip)[0].split(".")[0]
    except Exception:
        return ""


def scan_network():
    """Ping every address on the teacher's /24 network and report which PCs are on,
    and whether each is running Lab Monitor or is unmonitored."""
    base = lan_ip()
    if base == "127.0.0.1" or base.count(".") != 3:
        return {"ok": False, "reason": "No local network found on the teacher PC.", "devices": []}
    prefix = base.rsplit(".", 1)[0] + "."
    alive = []
    threads = []
    for i in range(1, 255):
        t = threading.Thread(target=_ping, args=(prefix + str(i), alive), daemon=True)
        t.start()
        threads.append(t)
    for t in threads:
        t.join(timeout=5)
    now = time.time()
    with state_lock:
        by_ip = {}
        for c in clients.values():
            online = now - c["last_seen"] < CFG["offline_after_seconds"]
            by_ip[c["ip"]] = (c["host"], online, c["user"], c["last_seen"])
    me = base
    devices = []
    for ip in sorted(set(alive) | set(by_ip), key=lambda x: [int(p) for p in x.split(".")]):
        host, online, user, status = "", None, "", ""
        if ip in by_ip:
            host, online, user, _ = by_ip[ip]
            status = "monitored_online" if online else "monitored_offline"
            name = host
        else:
            name = _rname(ip)
            status = "teacher" if ip == me else "unmonitored"
        devices.append({"ip": ip, "name": name or host, "user": user, "status": status,
                        "alive": ip in alive})
    counts = {"on": len(set(alive)),
              "monitored": sum(1 for d in devices if d["status"].startswith("monitored")),
              "unmonitored": sum(1 for d in devices if d["status"] == "unmonitored" and d["alive"])}
    return {"ok": True, "network": prefix + "0/24", "teacher_ip": me, "devices": devices, "counts": counts}


@app.route("/api/scan")
@require_admin
def api_scan():
    return jsonify(scan_network())


@app.route("/scan")
@require_admin
def scan_page():
    html = """<!doctype html><html><head><meta charset='utf-8'><title>Find PCs - Lab Monitor</title>
<meta name='viewport' content='width=device-width, initial-scale=1'><style>
body{font:15px/1.5 'Segoe UI',system-ui,sans-serif;max-width:820px;margin:0 auto;padding:20px;color:#1c2333;background:#f4f6fa}
h2{margin:0 0 4px} .muted{color:#6b7385;font-size:13px}
.btn{background:#2f6fec;color:#fff;border:0;padding:10px 18px;border-radius:9px;font:inherit;font-weight:600;cursor:pointer}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;margin-top:14px}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid #e3e7ef;font-size:14px}
th{background:#eef1f7;color:#6b7385}
.tag{font-size:12px;font-weight:700;padding:2px 9px;border-radius:99px}
.on{background:#e3f6ea;color:#1f9d55}.off{background:#eef1f7;color:#6b7385}
.warn{background:#fdecea;color:#dc2626}.me{background:#e6eefd;color:#2f6fec}
.sum{display:flex;gap:18px;margin:12px 0}.sum b{font-size:20px;display:block}
</style></head><body>
<h2>&#128269; Find PCs on the network</h2>
<p class='muted'>Shows every PC that is switched on. "Not monitored" = the PC is on but Lab Monitor isn't running on it &#8594; go install it there (use &#10133; Add PC).</p>
<div class='sum' id='sum'></div>
<button class='btn' onclick='scan()'>&#128260; Scan again</button>
<div id='out'><p class='muted'>Scanning...</p></div>
<script>
async function scan(){
  document.getElementById('out').innerHTML="<p class='muted'>Scanning the network, please wait ~5 seconds...</p>";
  document.getElementById('sum').innerHTML="";
  let j; try{ j=await (await fetch('/api/scan')).json(); }catch(e){ document.getElementById('out').innerHTML="<p>Could not scan.</p>"; return; }
  if(!j.ok){ document.getElementById('out').innerHTML="<p>"+j.reason+"</p>"; return; }
  document.getElementById('sum').innerHTML=
    "<div><b>"+j.counts.on+"</b>PCs on</div><div><b style='color:#1f9d55'>"+j.counts.monitored+"</b>monitored</div><div><b style='color:#dc2626'>"+j.counts.unmonitored+"</b>on but NOT monitored</div>";
  const T={monitored_online:["Monitored - online","on"],monitored_offline:["Monitored - offline","off"],unmonitored:["ON but NOT monitored","warn"],teacher:["This teacher PC","me"]};
  let rows="";
  for(const d of j.devices){ if(!d.alive && d.status!=='monitored_offline') continue;
    const t=T[d.status]||["?","off"];
    rows+="<tr><td>"+d.ip+"</td><td>"+(d.name||"-")+"</td><td>"+(d.user||"")+"</td><td><span class='tag "+t[1]+"'>"+t[0]+"</span></td></tr>"; }
  document.getElementById('out').innerHTML="<table><thead><tr><th>IP address</th><th>Name</th><th>User</th><th>Status</th></tr></thead><tbody>"+rows+"</tbody></table>";
}
scan();
</script></body></html>"""
    return Response(html, mimetype="text/html")


STUDENT_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "student"))


def _student_files():
    return {
        "WinHostSvc.exe": os.path.join(STUDENT_DIR, "WinHostSvc.exe"),
        "agent_config.json": AGENT_CONFIG_OUT,
        "INSTALL_ON_STUDENT_PC.bat": os.path.join(STUDENT_DIR, "INSTALL_ON_STUDENT_PC.bat"),
    }


@app.route("/download")
@require_admin
def download_page():
    files = _student_files()
    missing = [n for n, p in files.items() if not os.path.exists(p)]
    if missing:
        body = (f"<h2>Not ready yet</h2><p>These files are missing on the teacher PC: "
                f"<b>{', '.join(missing)}</b>.</p>"
                f"<p>On the teacher PC, run <b>student\\BUILD_AGENT_EXE.bat</b> first "
                f"(it builds WinHostSvc.exe and copies agent_config.json), then reload this page.</p>")
    else:
        body = ('<h2>Add this PC to Lab Monitor</h2>'
                '<a class="btn" href="/download/student.zip">⬇ Download installer (LabMonitor-student.zip)</a>'
                '<ol>'
                '<li>Click the button above and <b>save</b> the file, then <b>open the downloaded zip</b> '
                'and <b>Extract All</b>.</li>'
                '<li>In the extracted folder, <b>right-click</b> '
                '<code>INSTALL_ON_STUDENT_PC.bat</code> → <b>Run as administrator</b>.</li>'
                '<li>This PC appears on the dashboard in a few seconds. It then starts by itself at every login.</li>'
                '</ol>'
                '<p class="muted">No pen drive or USB needed. If Windows shows a security prompt, choose '
                '<b>Keep / More info → Run anyway</b> — the installer removes that tag automatically.</p>')
    html = ("<!doctype html><html><head><meta charset='utf-8'><title>Add a PC - Lab Monitor</title>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'><style>"
            "body{font:15px/1.5 'Segoe UI',system-ui,sans-serif;max-width:640px;margin:0 auto;padding:24px;color:#1c2333;background:#f4f6fa}"
            "h2{margin-top:0}.btn{display:inline-block;background:#2f6fec;color:#fff;text-decoration:none;"
            "padding:12px 20px;border-radius:10px;font-weight:600;margin:10px 0}.btn:hover{background:#255ad0}"
            "code{background:#e6eefd;padding:2px 6px;border-radius:4px}.muted{color:#6b7385;font-size:13px}"
            "ol{line-height:1.9}</style></head><body>" + body + "</body></html>")
    return Response(html, mimetype="text/html")


@app.route("/download/student.zip")
@require_admin
def download_zip():
    files = _student_files()
    if any(not os.path.exists(p) for p in files.values()):
        abort(404)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, path in files.items():
            z.write(path, name)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="LabMonitor-student.zip",
                     mimetype="application/zip")


@app.route("/api/settings", methods=["GET", "POST"])
@require_admin
def api_settings():
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        if isinstance(data.get("alert_keywords"), list):
            CFG["alert_keywords"] = [str(k).strip() for k in data["alert_keywords"] if str(k).strip()][:200]
            save_config(CFG)
    return jsonify(alert_keywords=CFG["alert_keywords"])


# ---------------------------------------------------------------- main
def main():
    load_known()
    threading.Thread(target=offline_watcher, daemon=True).start()
    threading.Thread(target=scheduler, daemon=True).start()
    threading.Thread(target=discovery_responder, daemon=True).start()
    ip = lan_ip()
    port = CFG["port"]
    with open(AGENT_CONFIG_OUT, "w", encoding="utf-8") as f:
        json.dump({"server": f"http://{ip}:{port}", "token": CFG["agent_token"]}, f, indent=2)
    url = f"http://localhost:{port}/"
    print("=" * 62)
    print("  LAB MONITOR - Teacher Server is running")
    print("=" * 62)
    print(f"  Dashboard     : {url}")
    print(f"  Login         : {CFG['admin_user']} / {CFG['admin_password']}")
    print(f"  This PC's IP  : {ip}   (students connect to http://{ip}:{port})")
    print(f"  Agent config  : {AGENT_CONFIG_OUT}")
    print(f"  History files : {LOG_DIR}")
    print("  Auto-discovery: ON (students find this PC automatically, even if the IP changes)")
    print("  Keep this window open. Close it to stop monitoring.")
    print("=" * 62)
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    from waitress import serve
    serve(app, host="0.0.0.0", port=port, threads=32, _quiet=True)


if __name__ == "__main__":
    main()
