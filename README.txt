=====================================================================
  LAB MONITOR  v1.6  -  watch and control every student PC from your desk
=====================================================================

FOLDERS
  teacher\   -> runs on YOUR (teacher) PC: the dashboard
  student\   -> builds and installs the agent on the student PCs

=====================================================================
  INSTALLATION
=====================================================================

STEP 1 - TEACHER PC (one time)
 1. Copy the "teacher" folder to e.g. C:\LabMonitor\teacher
 2. Right-click 1_SETUP_TEACHER.bat > Run as administrator
    (installs Python automatically if missing - needs internet)
 3. Double-click 2_START_TEACHER.bat
    - A black window opens: KEEP IT OPEN while the lab is in use.
    - The dashboard opens in your browser. Login: teacher / lab@123
    - The file agent_config.json is created (your IP + secret key).

 * Give the teacher PC a FIXED IP address (ask your network admin),
   otherwise student PCs can't find it after a restart.
 * Change the password: close the black window, open
   teacher\server_config.json in Notepad, change "admin_password",
   save, start 2_START_TEACHER.bat again.

STEP 2 - BUILD THE STUDENT PROGRAM (one time, on the teacher PC)
 1. Double-click student\BUILD_AGENT_EXE.bat  (2-5 minutes)
    - uses your Python, or installs one if needed (only once)
    - creates student\WinHostSvc.exe (student PCs do NOT need Python)
    - copies agent_config.json from the teacher folder
 2. Copy these 3 files to a pen drive:
       WinHostSvc.exe   agent_config.json   INSTALL_ON_STUDENT_PC.bat

STEP 3 - EACH STUDENT PC
 Right-click INSTALL_ON_STUDENT_PC.bat > Run as administrator.
 The PC appears on the dashboard within seconds. It starts by itself at
 every login. (Do this BEFORE blocking USB pen drives!)

 The program installs into a Windows-looking HIDDEN folder
    C:\ProgramData\Microsoft\Windows\WinHostSvc
 and the folder is LOCKED so students cannot delete it. The program is
 called WinHostSvc.exe so it looks like a Windows service. (The "student"
 folder in this download stays with YOU - students never see it.)

 To remove: UNINSTALL_FROM_STUDENT_PC.bat (as administrator) - this
 also removes all website / USB / Task Manager blocks.

UPDATING TO A NEW VERSION
 1. Close the black window, copy the new teacher files over the old
    ones (settings, password, timetable and history are kept), start.
 2. Run 1_SETUP_TEACHER.bat once more (it installs the two new packages
    needed for screen sharing), then 2_START_TEACHER.bat.
 3. Run BUILD_AGENT_EXE.bat again, then INSTALL_ON_STUDENT_PC.bat on
    each student PC (right-click > Run as administrator).

=====================================================================
  FEATURES (dashboard tabs)
=====================================================================

SCREENS
 * Live screens of all PCs, with student name, website and program.
   RED = alert word / blocked site or program.
 * Buttons for all PCs or the selected PCs: Lock, Unlock, Message,
   Open website, Close browsers, Close app, Run program, Log off,
   Restart, Shut down, Power on (Wake-on-LAN), Alert words.
 * SHARE MY SCREEN (projector mode): shows YOUR screen full-screen on
   all student PCs (or the selected ones) - good for demonstrations.
   Click "Share my screen", then "Stop sharing". Nothing is installed;
   students just see your screen until you stop.
 * Click a screen for the BIG VIEW:
     - running programs with a Close button for each
     - recent activity of that PC
     - CONTROL: use the student's mouse and keyboard (not shown to the
       student). Quick keys: Alt+F4, Ctrl+W, Win+D, Start, Type text.
       Shift+Esc stops control.
     - Block this site, Screenshot, Today's history

WEBSITES
 * Every website students visit (real address, also from Incognito),
   NEW sites marked, with a Block button.
 * Blocked list: type a site, or add a category (Social media, Games,
   Video/streaming, Adult).
 * Internet mode: Normal / Only allowed websites (exam mode) /
   No internet (in browsers).
 * Block Incognito/InPrivate, force SafeSearch, adult filter
   (Cloudflare Family DNS - ask your network admin first).
 * Works in Chrome, Edge, Brave, Firefox ("blocked by your
   organization") + the Windows hosts file for other browsers.

TIMETABLE
 * Lock screens during breaks (auto-unlock at the end), shut down /
   restart / log off at leaving time with a "save your work" warning,
   close browsers or send a message at set times. Choose the days.
 * Timetable ON/OFF switch for holidays and exams.
 * Uses the teacher PC's clock; the teacher program must be running.

CONTROLS
 * USB pen drives: Allow / Read-only (copy FROM pen drive only) /
   Block (also external disks, card readers, phone storage).
   A pen drive already plugged in may need to be re-plugged.
 * Block Task Manager (students can't close Lab Monitor).
 * Block uninstalling programs (hides the "Uninstall a program" page).
 * Block Registry Editor (regedit) so students can't undo protections.
 * The install folder is locked so it cannot be deleted by students.
 * Blocked programs: closed automatically when opened. Use the exact
   name (steam.exe) or a word (minecraft = name or window title).
   Quick add: Game launchers, Chat apps, Media/torrent.
 * Automatic evidence screenshots on alerts + screenshot gallery.

ACTIVITY LOG + HISTORY FILES
 Saved on the teacher PC in teacher\logs\YYYY-MM-DD\
    ALL-COMPUTERS.txt   every PC, in time order
    LAB-PC01.txt ...    one file per PC
    activity.csv        same data for Excel
    screenshots\        saved screenshots
 Event types:
    BROWSER  website: page title [address]     PRIVATE  private window
    BLOCKED  blocked site / program attempt    USING    program in use
    OPENED / CLOSED  program started / closed  RUNNING  open programs
    ONLINE / OFFLINE  PC on / off              PHOTO    screenshot saved
    TEACHER  your actions                      SCHEDULE timetable actions

=====================================================================
  GOOD TO KNOW
=====================================================================
 * Students must use STANDARD (non-administrator) Windows accounts.
   This is the single most important setting: a student who is an
   administrator can undo almost any protection. With standard accounts,
   the folder lock, USB block and tamper blocks all hold.
 * Website / USB / Task Manager blocks are applied by a hidden Windows
   task "WindowsHostService" (runs as SYSTEM, checks every 20 seconds)
   and STAY ACTIVE when the teacher PC is off.
 * Browsers show "Managed by your organization" - this is normal.
 * If Windows Defender warns about the "hosts file", choose Allow.
   Windows Defender may also warn about WinHostSvc.exe - choose Allow.
 * Firefox picks up website changes after it is restarted.
 * Screen sharing needs the teacher PC's screen; it is sent over the LAN
   about twice a second (fine for slides, not for video).
 * To cleanly remove everything, turn protections OFF in the dashboard,
   wait a minute, then run UNINSTALL_FROM_STUDENT_PC.bat on each PC.
 * Remote control can't click inside programs running as administrator
   (Task Manager, installers, UAC prompts) - Windows security rule.
 * Power on needs Wake-on-LAN enabled in each PC's BIOS.
 * All PCs must be on the same network.
 * Tell students the lab is monitored, with your principal's approval.

TROUBLESHOOTING
 * PC not appearing: on the student PC open http://<teacher-ip>:8000
   in a browser. Login box = network OK, check agent_config.json.
   No page = run 1_SETUP_TEACHER.bat again (firewall) and check the IP.
 * Websites tab empty: the PC needs the v1.3+ agent (rebuild/reinstall).
 * Send a photo of any error message to get help.
