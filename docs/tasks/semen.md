# Capture

## 1. Cloud storage

- Pick Cloudflare R2 or an S3 service for our sessions. Compare price, free space and download fees.
- Set it up and make upload, download and sync work, for example with rclone.
- Keys and passwords go in `.env`, never in git.
- Add the names of the new settings to `.env.example`.

## 2. Camera check at the start of the pipeline

- Before recording, `run.py` checks that all 4 cameras answer and send video. A camera that does not answer stops it with a clear message.
- A live view of all 4 cameras in one window, to check them before recording. I think you might have this already. Will check aswel. If you do nice, if not try to make that.

## 3. Smarter flash pick

- Sometimes a camera sees two light jumps and the flash is unsure.
- The real flash happens at about the same moment in all cameras (`ffmpeg_start` + flash time).
- When a camera is unsure, pick its candidate closest in time to the sure cameras. Only ask when it is still unclear.
- `check_sync()` in `pipeline.py` already works out these times, but only warns after the pick. Use it before asking.
- Test on `2026-11-17_s01_demo`: cam3 should pick frame 739 by itself.

## 4. Docs

Write `docs/capture_and_preparation/README.md`: camera setup, recording with `run.py`, the flash, storage and sync, the camera check.

## Done when

- a session can be uploaded and downloaded with one command
- `run.py` checks the cameras first
- the live view works
- an unsure camera is picked by time when the others are sure
- docs written
