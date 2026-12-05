# 📥 Installation Guide — step by step

This guide takes you from the downloaded files to a working lab. Do everything on the
**teacher PC that stays in the lab** (not a personal laptop), on the **same network** as the
student PCs.

> Terms used here:
> - **Teacher PC** = the PC you watch from (runs the dashboard/server).
> - **Student PC** = a PC you want to watch (runs the small background program).

---

## What you need

- The project files (this repository) on the teacher PC.
- A **pen drive** (or a shared network folder) to carry 3 files to each student PC.
- The **administrator password** for the student PCs.
- All PCs on the **same local network**.

---

## PART A — Teacher PC (do once)

### Step 1 — Get the files onto the teacher PC
Download this repository (green **Code** button → **Download ZIP**) and extract it. You'll
see two folders: **`teacher`** and **`student`**.

### Step 2 — Set up the teacher side
1. Open the **`teacher`** folder.
2. **Right-click `1_SETUP_TEACHER.bat` → Run as administrator.**
   - It installs Python automatically if it's missing (needs internet **once**, on this PC only).
   - It opens the firewall port (8000) so student PCs can connect.
   - Wait for **"Done"**, then press a key.

### Step 3 — Start the dashboard
1. Double-click **`2_START_TEACHER.bat`**.
2. A **black window** opens — **keep it open** while the lab is in use. Closing it stops monitoring.
3. Your browser opens the dashboard. Log in: **`teacher`** / **`lab@123`**.
4. A file **`agent_config.json`** is now created in the `teacher` folder (it holds this PC's
   IP address and a secret key the student PCs use).

The black window shows a line like:
```
This PC's IP  : 192.168.1.5   (students connect to http://192.168.1.5:8000)
```
That IP is your **teacher address**. Note it down.

### Step 4 — Change the password (recommended)
1. Close the black window.
2. Open **`teacher\server_config.json`** in Notepad.
3. Change `"admin_password": "lab@123"` to your own password. Save.
4. Start `2_START_TEACHER.bat` again.

### Step 5 — Fixed IP? Not needed (auto-discovery)
Student PCs **find the teacher PC automatically** on the local network, so you do **not** need a
fixed IP. The teacher PC can even move between **school and home** (different IPs) — the students
re-find it each time. (A fixed IP is still fine if you have one, but it's optional.)

For this to work, the teacher's firewall must allow the discovery message — `1_SETUP_TEACHER.bat`
opens both the TCP and UDP rules on port 8000 for you. Auto-discovery works on a normal flat lab
network; it does not cross separate subnets/VLANs (if your lab is split across VLANs, keep the
teacher on the same one as the students).

---

## PART B — Build the student program (do once, on the teacher PC)

### Step 6 — Build it
1. Open the **`student`** folder.
2. Double-click **`BUILD_AGENT_EXE.bat`** (takes 2–5 minutes).
   - It uses the Python already installed, builds **`WinHostSvc.exe`**, and copies
     `agent_config.json` from the `teacher` folder automatically.
3. Wait for **"DONE. Copy these 3 files to a pen drive"**.

### Step 7 — Collect the 3 files
From the `student` folder, copy these onto a **pen drive**:
- `WinHostSvc.exe`
- `agent_config.json`
- `INSTALL_ON_STUDENT_PC.bat`

---

## PART C — Each student PC

### Step 8 — Install (two ways)

**Easiest — from the student PC's browser (no pen drive, no USB):**
1. On the student PC, open a browser and go to the teacher's address, e.g. `http://<teacher-ip>:8000` — or click **➕ Add PC** at the top of the dashboard, which opens `/download`.
2. Log in (`teacher` / your password) and click **Download installer (LabMonitor-student.zip)**.
3. Open the downloaded zip → **Extract All** → in the extracted folder **right-click `INSTALL_ON_STUDENT_PC.bat` → Run as administrator**.

**Or — with a pen drive:**


1. Plug in the pen drive.
2. **Right-click `INSTALL_ON_STUDENT_PC.bat` → Run as administrator.**
3. Within a few seconds the PC appears on your dashboard.

What the installer does:
- Copies the program into a hidden, Windows-looking, **locked** folder:
  `C:\ProgramData\Microsoft\Windows\WinHostSvc`
- Starts it now and sets it to start at **every login**.
- Sets up a background task that keeps blocking rules active even when the teacher PC is off.

Repeat Step 8 on **every** student PC.

> **Do this BEFORE you switch USB pen drives to "Block"** in the dashboard — otherwise the
> pen drive you're installing from stops working.

### Step 9 — Give each student PC a UNIQUE name ⚠️ IMPORTANT
If your PCs were set up by **copying one Windows image** (very common in labs), they all have
the **same computer name** — and then they all show up on **one card** in the dashboard.

On each student PC:
1. Press **Windows key**, type **Rename this PC**, open it.
2. Give a unique name: `LAB-PC01`, `LAB-PC02`, … (letters, numbers, hyphens; no spaces).
3. **Restart** the PC.

After restart each PC shows as its own card. You do **not** need to reinstall.

---

## PART D — Important settings

### Step 10 — Use STANDARD (non-admin) student accounts
This is the single most important setting. With standard accounts, students cannot delete the
tool, uninstall programs, or undo the blocks — even when your teacher PC is off. See
[SECURITY.md](SECURITY.md) for how to set this up properly (and how to stop the "break admin"
tricks students find online).

---

## Daily use

Each day, just start **`2_START_TEACHER.bat`** on the teacher PC and keep the black window
open. Student PCs connect on their own. Open the dashboard at `http://<teacher-ip>:8000`
(or `http://localhost:8000` on the teacher PC itself).

### From your phone
On a phone on the **same Wi-Fi**, open `http://<teacher-ip>:8000` in Chrome and log in. Use
the browser menu → **Add to Home screen** to get an app-like icon.

---

## 🔁 Updating to a new version

1. Close the black teacher window. Copy the new `teacher` files over the old ones (your
   password, settings, timetable and history are kept). Run `1_SETUP_TEACHER.bat` once more
   (in case new packages are needed), then `2_START_TEACHER.bat`.
2. Run `student\BUILD_AGENT_EXE.bat` again.
3. Run `INSTALL_ON_STUDENT_PC.bat` (as admin) on each student PC.

## 🗑️ Removing it

On a student PC, run **`UNINSTALL_FROM_STUDENT_PC.bat`** as administrator. It stops the
program, clears all website/USB/program blocks and restrictions, and removes the folder.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|--------|-----|
| **A PC doesn't appear** | On that PC open `http://<teacher-ip>:8000` in a browser. **Login box appears** → program isn't running (see next row). **Nothing loads** → that PC is on a different network/Wi-Fi than the teacher PC. |
| **All PCs show on ONE card** | They share the same computer name. Give each a **unique name** (Step 9) and restart. |
| **Program missing on a student PC** (`C:\ProgramData\Microsoft\Windows\WinHostSvc` empty or absent) | Windows Defender likely deleted it. Open **Windows Security → Virus & threat protection → Protection history**, **Allow/Restore** the item, add an **exclusion** for that folder, then run `INSTALL_ON_STUDENT_PC.bat` again as admin. |
| **"python is not recognized"** | Re-run `1_SETUP_TEACHER.bat` as admin, or install Python from python.org and tick **"Add python.exe to PATH"**. |
| **Websites tab empty** | The PC needs the current agent — rebuild with `BUILD_AGENT_EXE.bat` and reinstall. |
| **Screen blank only on some PCs** | Those PCs are at the Windows login screen — the screen shows only after a student logs in. |
| **"Publisher could not be verified / Are you sure you want to run" every start** | The files were copied over a network and carry a "from another computer" tag. The installer now removes it automatically (`Unblock-File`); just re-run `INSTALL_ON_STUDENT_PC.bat` as admin. (Manual fix: right-click the exe → Properties → tick **Unblock** → OK.) |
| **`WinHostSvc.exe` missing on the TEACHER PC** | That's normal — it only installs on **student** PCs. |

For bigger labs (50–300 PCs), see **[SCALING.md](SCALING.md)**.
