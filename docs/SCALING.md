# 📈 Scaling — 50 to 300 PCs

Lab Monitor has **no built-in limit** on the number of PCs. The practical limit is your
**teacher PC** and your **network**, not the software. This page gives exact settings for
each lab size.

## How the load works

Each student PC sends one small screenshot every *interval* seconds. So:

- **Network use** ≈ (number of PCs × picture size) ÷ interval. Easy to keep small.
- **Teacher PC CPU** — mostly idle; it just receives pictures and serves the page.
- **The real limit** is the **teacher's web browser** drawing many live thumbnails at once,
  and its RAM. This is what you tune for big labs.

You tune two numbers in **`teacher\server_config.json`** (then restart `2_START_TEACHER.bat`):

- `interval_seconds` — how often each screen refreshes (bigger = lighter).
- `thumb_width` — picture width in pixels (smaller = lighter).
- `offline_after_seconds` — how long before a silent PC is marked offline (raise it as the lab grows).

> When you click a single PC to watch it closely, it always refreshes fast and sharp,
> regardless of these settings.

---

## 📋 Recommended settings by lab size

| PCs | `interval_seconds` | `thumb_width` | `offline_after_seconds` | Teacher PC | Network | Approx. network use |
|-----|:---:|:---:|:---:|-----------|---------|--------------------|
| **50**  | 5  | 800 | 20 | i3 / 8 GB | Wired or good Wi-Fi | ~4–5 Mbit/s |
| **100** | 8  | 640 | 25 | i5 / 8–16 GB | **Wired** gigabit | ~4 Mbit/s |
| **150** | 10 | 600 | 30 | i5-i7 / 16 GB | **Wired** gigabit | ~4 Mbit/s |
| **200** | 12 | 520 | 35 | i7 / 16 GB | **Wired** gigabit | ~4 Mbit/s |
| **250** | 15 | 480 | 40 | i7 / 16–32 GB | **Wired** gigabit | ~3–4 Mbit/s |
| **300** | 18 | 440 | 45 | i7 / 32 GB | **Wired** gigabit | ~3–4 Mbit/s |

Example `server_config.json` for **200 PCs**:
```json
{
  "interval_seconds": 12,
  "thumb_width": 520,
  "offline_after_seconds": 35
}
```
(Change only these lines; leave the rest as they are.)

---

## 🔑 The key recommendation for large labs: split by room

One teacher PC can comfortably watch **up to ~100–150 PCs**. Beyond that, the **browser**
(not the software) becomes the bottleneck when drawing 200–300 live thumbnails.

The clean, reliable way to run **200 / 250 / 300** PCs is to run **more than one teacher
server**, usually **one per lab/room** — which also matches how the PCs are physically
arranged:

| Total PCs | Suggested setup |
|-----------|-----------------|
| up to 150 | **1** teacher server |
| 200 | **2** teacher servers (~100 each), e.g. one per room |
| 250 | **2–3** teacher servers (~85–125 each) |
| 300 | **3** teacher servers (~100 each) |

Each teacher server is just another PC running `2_START_TEACHER.bat`. They're independent and
don't interfere. You open each one's dashboard in its own browser tab
(`http://<room1-ip>:8000`, `http://<room2-ip>:8000`, …), or watch each room from its own
teacher PC.

> A single powerful teacher PC (i7/i9, 32 GB, wired gigabit) **can** push to ~250–300 in one
> dashboard if you make the cards small (see below), but splitting by room is smoother, and if
> one server restarts you don't lose sight of every PC at once.

---

## 👀 Making a big dashboard easy to watch

- Use the **Size slider** (top-right of the Screens tab) to make cards **smaller** so more
  fit on screen without scrolling.
- Don't leave a single PC's **big view** open all the time — it refreshes that one fast and
  adds load. Open it only when you need a close look.
- Use **Chrome** or **Edge** (they handle many live images best).
- **Select** a group of PCs first, then use the toolbar buttons, to act on part of the lab.

---

## ✅ Network & hardware checklist for 100+ PCs

- **Wired gigabit** switches and cabling for the teacher PC (and ideally the students). Wi-Fi
  struggles with 100+ simultaneous clients.
- **Fixed IP** on every teacher PC.
- All PCs and the teacher PC on the **same subnet/VLAN** (e.g. all `192.168.1.x`). If student
  Wi-Fi is isolated from the lab LAN, the agents can't reach the teacher PC.
- Give each PC a **unique computer name** (`LAB-PC001` … `LAB-PC300`). This is the #1 cause of
  "all PCs show on one card".
- Teacher PC: close other heavy programs; 16 GB RAM is comfortable from ~100 PCs up.

---

## 🧰 If one teacher PC must watch 250–300 (advanced)

If you really want a single dashboard for 250–300 PCs:

1. Use the big-lab settings above (`interval_seconds` 15–18, `thumb_width` 440–480).
2. Teacher PC: **i7/i9, 32 GB RAM, wired gigabit**, Chrome/Edge.
3. Keep cards small with the Size slider.
4. Expect the dashboard page to use a lot of RAM — that's the browser drawing hundreds of live
   images.
5. The server itself handles the requests easily; if you ever see it struggle, raise
   `interval_seconds` further.

For most schools, **splitting by room is the better answer** — simpler, smoother, and more
reliable.

---

## Quick reference — just the numbers

```
 50 PCs : interval 5,  thumb 800, offline 20   (1 server)
100 PCs : interval 8,  thumb 640, offline 25   (1 server)
150 PCs : interval 10, thumb 600, offline 30   (1 server)
200 PCs : interval 12, thumb 520, offline 35   (2 servers ≈100 each)
250 PCs : interval 15, thumb 480, offline 40   (2–3 servers)
300 PCs : interval 18, thumb 440, offline 45   (3 servers ≈100 each)
```
