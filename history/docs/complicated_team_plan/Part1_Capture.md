# Part 1 - Capture and data

Owner: Capture and data role.

**Goal:** four videos per session, no quality loss, safely stored, with a
known time offset between cameras.

---

## 1. Setup - once

| Step | What | Why |
|------|------|-----|
| Place and fix | Mount rigidly, never touch again | A 1 mm move breaks calibration silently |
| Label | "CAM1".."CAM4" sticker on each camera, plus a room map | "Far left" depends on where you stand |
| Lock settings | Fixed resolution and fps, **manual exposure, focus, white balance** | Auto-exposure changes colours mid-video |
| Reference photo | One still of the empty track per camera | Check later: has the camera moved? |

| ID | Position |
|----|----------|
| cam1 | Far left |
| cam2 | Far right |
| cam3 | Close left |
| cam4 | Close right |

Record positions in `configs/cameras.yaml` (`mount_description`). The far
cameras are more slanted, so they have more height error (Part 2).

---

## 2. Synchronisation

**Two problems:**

- **Start offset** - four record buttons are never pressed at the same instant
- **Drift** - clocks run at slightly different speeds (~0.18 s per hour)

**Precision needed:** within one frame (33 ms at 30 fps). A car at 2 m/s
moves ~7 cm in that time.

| Option | Fixes | Needs |
|--------|-------|-------|
| Hardware trigger | Offset + drift | Industrial cameras |
| Network time (NTP/PTP) | Offset + drift, mostly | IP cameras with support |
| **Physical event** (lights, flash, clap) | Offset, and drift if repeated at the end | Nothing |
| Audio matching | Offset | Microphones |

**Recommendation:** switch the **lights off and on at the start and end of
every recording**, even if the cameras have NTP. Start gives the offset,
start + end gives the drift. Keep recordings to 5-10 min.

- Use the moment the lights go **off** - it is instant, switching on can
  flicker
- Exposure must be locked, or the camera brightens the dark frames

### Store the offset, do not cut the video

Trimming re-encodes (quality loss), or with `ffmpeg -c copy` only cuts at
keyframes (off by up to seconds). Instead, store the lights-off frame per
camera in `session.yaml` and let code skip to it:

```python
cap = cv2.VideoCapture("cam2.mp4")
cap.set(cv2.CAP_PROP_POS_FRAMES, 58)   # lights-off frame of cam2
```

Finding the frame automatically (biggest brightness drop):

```python
brightness = []
while True:
    ok, frame = cap.read()
    if not ok:
        break
    brightness.append(frame.mean())
lights_off = int(np.argmin(np.diff(brightness))) + 1
```

Phones often record at a variable frame rate. Use frame timestamps, or
convert to constant fps into `data/processed/`.

---

## 3. Storage

**No quality loss:** never send videos through WhatsApp, Teams chat or
YouTube (they re-encode). Cloud drives and disks store files unchanged.

**Raw is read-only.** Anything derived goes into `data/processed/`.

**Size:** ~5-10 GB per hour per camera at 1080p30. Expect 100-300 GB total.
Never in git.

```
Cameras --> Laptop (incoming/) --> ingest script
                                        |
                                        +--> External drive  (master copy)
                                        +--> Cloud           (team access, backup)
```

**3-2-1 rule:** 3 copies, 2 kinds of storage, 1 somewhere else. An
external drive alone is not enough - one person at a time, same bag as the
laptop.

- SSD over HDD, formatted exFAT (WSL sees it at `/mnt/d/`)
- Label it "PENALTY-SYSTEM RAW - MASTER", track who has it
- Clear cards and laptop only once files are **verified in two places**

---

## 4. Naming and session log

```
raw/
  2026-10-02_s01_track2/
    cam1.mp4 ... cam4.mp4
    session.yaml
    checksums.txt
```

`session.yaml`, filled in right after recording:

```yaml
date: 2026-10-02
operator: <name>
track: track_2
lighting: ceiling lights on, blinds closed
camera_settings: 1080p30, exposure locked
content: "5 clean laps, then 2 deliberate touches in turn 2"
original_filenames: {cam1: VID_0012.mp4, cam2: ..., cam3: ..., cam4: ...}
sync_frames: {cam1: 45, cam2: 58, cam3: 41, cam4: 50}
sync_frames_end: {cam1: 9012, cam2: 9024, cam3: 9009, cam4: 9017}
notes: "person walked through cam3 view at ~1:20"
```

`original_filenames` lets a cam2/cam3 mix-up be traced.

---

## 5. Session checklist

**Before:** cameras match reference photos, settings locked, batteries and
space OK.

**Recording:** start all four, lights off/on, drive, lights off/on, stop
all four.

**After:** copy to `incoming/`, run ingest script, fill in `session.yaml`,
copy to external drive and verify checksums, upload to cloud, only then
clear cards.

---

## 6. Tools

| Tool | Used for |
|------|----------|
| **FFmpeg / ffprobe** | Check fps, resolution, variable frame rate, extract frames |
| **OpenCV** `VideoCapture` | Read videos frame by frame |
| **NumPy** | Brightness per frame for the sync finder |
| **rclone** | Copy to OneDrive / Google Drive, verify |
| **sha256sum** | Checksums: `sha256sum *.mp4 > checksums.txt`, check with `-c` |
| **PyYAML** | `session.yaml` |

---

## 7. Deliverables

1. Storage location for all six, plus backup
2. Naming convention and `session.yaml` template
3. Session checklist
4. **Ingest script** - folder, rename, checksums, `session.yaml` template,
   ffprobe check
5. **Sync finder script** - finds lights-off frames, writes `sync_frames`

---

## 8. Open questions

- [ ] Which cameras? SD card, USB or network?
- [ ] NTP, manual exposure supported?
- [ ] Resolution and fps
- [ ] Cloud quota - is 300 GB OK?
- [ ] Who keeps the external drive?
