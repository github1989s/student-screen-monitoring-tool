# 🔒 Keeping students from removing it

This is the most important page. The software features (locked folder, block Task Manager,
auto-restart) stop **ordinary** students. But protection ultimately depends on **how the
Windows PCs are set up**, not on the tool alone. This page explains the honest truth and the
layered setup that actually works — including against the "break admin" tricks students find
online.

---

## The honest truth about administrator accounts

**If a student logs in as an administrator, no monitoring tool can fully protect itself** —
not this one, not paid ones like Veyon or NetSupport. An administrator is the "master key" to
Windows: it can take ownership of any folder, end any program, uninstall anything and undo any
setting. This is by design in Windows.

👉 So the foundation is: **students must use Standard (non-administrator) accounts.**

---

## What the tool already does (against casual tampering)

Even against an admin student who just *tries* to close it:

- **Hidden, system-named, locked folder** — installed at
  `C:\ProgramData\Microsoft\Windows\WinHostSvc`, set so Standard users get read-only access
  (can't delete or change it).
- **Auto-restart every minute** — a SYSTEM background task relaunches it if it was closed.
- **Restarts at every login** — via the Run key.
- **Can block Task Manager and Registry Editor** — removes the easy ways to kill it.
- **Blocks survive the teacher PC being off** — rules are enforced locally on each PC.

A student who just closes the program or deletes the folder once will find it back within a
minute or at the next login. That handles the large majority of students.

But a knowledgeable admin can still disable the task, kill the processes, take ownership, or
boot from a USB. No software can stop its own administrator. The fix is to remove that power.

---

## ✅ The setup that actually works (layered defense)

Students share online tricks like booting a USB stick to reset the admin password (the
`utilman.exe` / Sticky-Keys trick), Safe Mode, or password-reset tools. **Every one of those
needs to boot the PC from external media or reach the drive offline.** Close those doors and
the tricks stop working. Do these in order — the first two matter most.

### 🥇 Layer 1 — Lock the BIOS/UEFI (stops most online tricks)
Almost every "break admin" video starts with *"boot from a USB."* Block that:
1. Enter BIOS/UEFI at startup (**Del**, **F2**, or **Esc** — depends on the PC brand).
2. Set a **Supervisor/Admin BIOS password** (keep it secret).
3. Set **boot order** to the internal hard disk **first**.
4. **Disable USB boot / external boot**, and turn **Secure Boot ON**.
5. Save and exit.

Now the student can't boot their USB stick, so the password-reset trick can't even start.

### ⚠️ The exact "Reset Windows password without data loss" trick (utilman / WinRE)

A popular YouTube trick resets any Windows password (admin included) **offline**: boot a Windows
installer USB **or** open the built-in Recovery screen (Shift+Restart, or force-off 3x), get a
Command Prompt, swap `utilman.exe` with `cmd.exe`, then open a SYSTEM command prompt at the login
screen and run `net user` to reset the password. Because it's offline, Standard accounts alone do
NOT stop it. Defeat it with all three of these:

1. **BitLocker ON** (Layer 2 below) — the drive is encrypted, so the recovery command prompt can't
   modify `utilman.exe` without the recovery key. This is the decisive defense.
2. **Disable the Recovery command prompt** — on each PC, in an admin Command Prompt run:
   `reagentc /disable`  (check with `reagentc /info`; undo with `reagentc /enable`). This removes
   the Shift+Restart Command-Prompt path that needs no USB.
3. **BIOS Admin password + disable USB boot** (Layer 1 above) — stops the installer-USB version.

With all three, the installer-USB route is blocked, the recovery route is removed, and even a
command prompt can't change the encrypted drive.

### 🥈 Layer 2 — Turn on BitLocker (stops offline drive tampering)
Encrypts the drive, so removing it or booting another OS can't read or change your files —
this is what actually defeats the `utilman` password-reset trick.
- Search **"Manage BitLocker"** → turn it on for the C: drive. **Save the recovery key**
  somewhere safe (not on that PC).

### 🥉 Layer 3 — "Reboot to restore" software (self-healing lab)
The closest thing to a magic switch for labs, and widely used:
- Install **Reboot Restore Rx (free)** or **Deep Freeze (paid)**.
- It snapshots the clean PC (with the monitoring tool installed).
- **Any change a student makes — deleting the tool, changing settings, breaking Windows — is
  undone on the next reboot**, with the tool back in place.

### Layer 4 — Standard accounts + secret admin account
On each PC:
1. Create a secret admin account for yourself first (so you don't lock yourself out):
   **Settings → Accounts → Other users → Add account → "I don't have this person's sign-in
   information" → Add a user without a Microsoft account.** Name it e.g. `labadmin`, set a
   strong password, then **Change account type → Administrator**.
2. Set the **student account to Standard**: select it → **Change account type → Standard User**.
3. Log in as `labadmin` and run `INSTALL_ON_STUDENT_PC.bat` once more so the folder lock
   applies against the now-standard student account.

---

## Recommended priority for a school lab

1. **BIOS password + disable USB boot** on every PC (free, stops most tricks).
2. **Standard student accounts** + secret admin password.
3. **Reboot Restore Rx (free)** so any change self-heals on reboot.
4. **BitLocker** where supported.

With these, a student would have to defeat a BIOS password **and** disk encryption **and**
survive a reboot — well beyond "I watched a video."

---

## Quick test

1. Log into a student PC as the **student (standard)** account.
2. Try to delete `C:\ProgramData\Microsoft\Windows\WinHostSvc`.
3. It should say **"You need permission to perform this action"**. ✅

If it lets you delete it, that account is an **administrator** — convert it to Standard
(Layer 4).

---

## Reminder

Use this only on computers you own/administer, tell students the lab is monitored, follow your
institution's policy and local law, and keep logs and screenshots secure.
