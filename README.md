# 🖥️ Lab Monitor — Student Screen Monitoring Tool

A free, self-hosted tool for a school/college computer lab. The **teacher** watches every
**student PC** live from one dashboard in a web browser (PC or phone), and can lock screens,
block websites and programs, control a PC remotely, share the teacher's screen, run a daily
timetable, and keep a full history — all over the local network (LAN), with **no internet
and no cloud** required.

Think of it as a free, do-it-yourself alternative to Veyon / NetSupport School.

> **Authorized use only.** Use this on computers you own or administer (e.g. a school lab),
> and tell students the lab is monitored. Get your institution's approval first.

---

## ✨ Features

| Area | What you can do |
|------|-----------------|
| **Live screens** | See every PC's screen in a grid, refreshing every few seconds. Student name, current website and program shown under each. Red = alert. |
| **Control one PC** | Click a screen for a big view: use its mouse & keyboard remotely, see running programs (with a Close button each), recent activity. The student is **not** notified. |
| **📡 Share my screen** | Project **your** screen full-screen onto all (or selected) student PCs — great for demos. |
| **🔒 Lock / message** | Lock screens with your text, send pop-up messages, to all or selected PCs. |
| **🌐 Website control** | See every site visited (real address, even Incognito). Block sites, whole categories (Social/Games/Video/Adult), force SafeSearch, block private windows. "Exam mode" = only allowed sites. |
| **⛔ Program control** | Blocked programs (e.g. games) close automatically when opened. One-click presets for game launchers, chat apps, downloaders. |
| **🔌 Device control** | USB pen drives: Allow / Read-only / Block. Block Task Manager, Registry Editor, and uninstalling programs. |
| **⏰ Timetable** | Auto-lock during breaks (auto-unlock after), auto shut down / restart at leaving time with a "save your work" warning, on chosen days. |
| **📜 History** | Everything saved as plain-text files + CSV per day, plus automatic evidence screenshots on alerts. |
| **⚡ Power** | Remote shut down / restart / log off, and power-on by Wake-on-LAN. |

Works fully offline on your LAN. The dashboard also works from your **Android/iPhone** browser.

---

## 🏗️ How it works

```
   STUDENT PCs (any number)                      TEACHER PC
 ┌─────────────────────────┐             ┌──────────────────────────┐
 │  WinHostSvc.exe (agent)  │  screens →  │  server.py (Python)      │
 │  - sends screen + info   │ ──────────► │  - collects everything   │
 │  - obeys commands        │ ◄────────── │  - serves the dashboard  │
 │  - enforces blocks       │  commands   │  http://<teacher-ip>:8000│
 └─────────────────────────┘             └──────────────────────────┘
                                                      ▲
                                          Teacher opens in a browser
                                          (PC or phone, same network)
```

- **Teacher PC** runs a small Python web server (`teacher/`). No internet needed.
- **Student PCs** run a tiny background program (`student/` → built into `WinHostSvc.exe`).
- Everything talks over your **local network**. All PCs must be on the same LAN.

---

## 🚀 Quick start (small lab)

1. **Teacher PC:** run `teacher\1_SETUP_TEACHER.bat` (as admin), then `teacher\2_START_TEACHER.bat`.
   The dashboard opens; log in with `teacher` / `lab@123`.
2. **Build the student program:** run `student\BUILD_AGENT_EXE.bat` → creates `WinHostSvc.exe`.
3. **Each student PC:** copy `WinHostSvc.exe`, `agent_config.json`, `INSTALL_ON_STUDENT_PC.bat`
   to it and run `INSTALL_ON_STUDENT_PC.bat` as administrator.

👉 **Full step-by-step guide: [docs/INSTALL.md](docs/INSTALL.md)**

---

## 📚 Documentation

- **[docs/INSTALL.md](docs/INSTALL.md)** — complete step-by-step install (teacher + every student PC), with pictures of each step described, and troubleshooting.
- **[docs/SCALING.md](docs/SCALING.md)** — exact settings & hardware for **50, 100, 150, 200, 250, 300** PCs.
- **[docs/SECURITY.md](docs/SECURITY.md)** — how to stop students uninstalling/deleting it (standard accounts, BIOS lock, BitLocker, reboot-restore). **Read this — it's the most important part.**
- **README.txt** — the same install guide in plain text, included for offline use.

---

## ✅ Requirements

- **Teacher PC & student PCs:** Windows 10 or 11.
- **Python** on the teacher PC only (the setup installs it automatically). Student PCs need **nothing** extra — they run a built `.exe`.
- All PCs on the **same local network** (LAN / same Wi-Fi/router).
- The student PCs **find the teacher PC automatically** on the network (auto-discovery), so a fixed IP is **not required** — the teacher PC can even move between school and home.

---

## 🔑 Default login & changing the password

- Default: **`teacher` / `lab@123`**
- Change it in `teacher\server_config.json` (`"admin_password"`), then restart the server.
- **Never commit** `server_config.json`, `agent_config.json`, or `logs/` — they hold your password, IP and student data. (They're in `.gitignore`.)

---

## 🧪 Tested

The teacher server, the student agent logic, and the dashboard are covered by an automated
test suite (171 checks across the HTTP API, the Windows agent logic with a simulated
Windows layer, and a real-browser click-through of every tab). The actual Windows `.exe`
behaviour should still be verified on 1–2 real PCs before a full rollout.

---

## ⚖️ Responsible use

This tool is for **authorized classroom/lab monitoring on computers you administer**. Inform
students that the lab is monitored, follow your institution's policy and local law, and keep
logs and screenshots secure. Do not use it to monitor people or devices you don't have
authority over.

## License

MIT — see [LICENSE](LICENSE).
