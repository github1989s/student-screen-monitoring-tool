# 🔌 USB-Control.bat — admin-only USB on/off switch

A tiny standalone tool to **disable or enable USB pen drives** (and external disks) on a
Windows PC. Keyboard and mouse are **not** affected.

## How to use
1. **Right-click `USB-Control.bat` → Run as administrator.**
   (If a student double-clicks it, Windows asks for the administrator password — so only an
   admin can use it.)
2. A menu appears showing the current status:
   - **1** = Disable USB pen drives (block)
   - **2** = Enable USB pen drives (allow)
   - **3** = Refresh status
   - **4** = Exit
3. A pen drive already plugged in may need to be removed and re-inserted to take effect.

## How it works
It uses the Windows **Service Control** command (`sc config USBSTOR ...`) to turn the USB
storage driver off (`disabled`) or on (`demand`). You never open the Registry Editor yourself.
Only USB **storage** is affected — USB keyboards, mice, printers, etc. keep working.

## Note if you also use Lab Monitor
Lab Monitor already has USB control in its dashboard (**Controls → USB pen drives**). If the
Lab Monitor agent is installed **and** set to "Allow", its background task will re-enable USB
within about a minute, overriding this tool. So:
- On PCs **with** Lab Monitor → use the **dashboard** (Controls tab) to block USB, or set it to
  "Block" there; use this tool on PCs where the agent isn't running.
- On PCs **without** Lab Monitor → this tool is a perfect standalone switch.
