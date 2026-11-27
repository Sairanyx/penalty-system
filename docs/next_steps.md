# Next steps

Ideas to make the pipeline safer, faster and easier to use. Nothing here is built yet. Each idea has a short opinion under it.

## 1. Safer runs

- **Auto rename everywhere, unless you say otherwise:** no step ever overwrites or mixes old output. This counts for every step: recording, flash, frame cuts, detection, fusion and penalties. When the output already exists, the new one gets a new name, for example `detections_2/` or `penalties_2026-11-17_1430/`. Only `--overwrite` replaces the old one on purpose. Recording already does this for sessions (`_s01`, `_s02`, ...), but `--folder` with an existing name stops with an error instead of picking a new name.
- **Checkpoints:** every step writes to a temporary file first and renames it only when it is complete. A step stopped halfway leaves the last good checkpoint untouched.
- **Skip what is done:** a step whose output already exists is skipped. Use `--force` to run it again.
- **Frame cuts with their settings in the name:** cutting jpg frames again with another `--fps` now mixes old and new frames in `training/all/`, so today you have to delete the folder first. Instead, every cut gets its own folder named after its settings, for example `training/fps10_skip2/` and `training/fps3_skip2/`. Cutting with the same settings again skips the frames that exist, cutting with new settings makes a new folder. Old cuts are never overwritten or mixed, and the folder name tells which fps it was. `selected/` then says which cut its frames came from.

> Opinion: easy and very useful. Do this first, it protects all the data.

## 2. One command

- Semen's one-liner: record, find the flash, detect, fuse and score in one go.
- Each step still works on its own, so one step can be run again by hand.

- **Fix:** `record.py` prints an `EOFError` when it is not started from a real terminal, for example from another script. It waits for Enter to stop, but there is no keyboard. The recording is still fine. The one-liner must handle this.

- **Clear terminal output:** every step prints when it starts, a progress line, how long it took and what it saved. At the end one summary, for example:

  ```
  [1/6] Record ........ done  62 s   data/raw/2026-11-17_s01_demo/
  [2/6] Flash ......... done  25 s   cam1 307, cam2 306, cam3 303, cam4 296
  [3/6] Detect ........ done  70 s   1718 / 1810 / 1858 / 1701 detections
  [4/6] Metres ........ done   1 s
  [5/6] Fuse .......... done   1 s   1297 rows, 5 laps
  [6/6] Penalties ..... done   1 s   mean 15.1, 9 events
  ```

> Opinion: keep the separate scripts. The one-liner just calls them in order.

## 3. Storage and sync

- One shared place for all sessions, easy to upload, download and sync.
- **Suggestion: Cloudflare R2.** Cheap, no download fees, 10 GB free, works with `rclone`.
- Sync automatically at the end of a run with one `rclone sync` command.
- Upload the small result files always. Upload the big videos only when needed.

> Opinion: R2 is the simplest good option. The school OneDrive blocks rclone, so it cannot sync automatically.

## 4. Speed

Measured on a 1 min run, laptop plugged in, power mode on performance:

| Step | Now | With threads |
|---|---|---|
| find_flash | 25 s, already uses threads | |
| detect_car | 70 s, one camera after another | 43 s, tested, same output |
| world, fuse, plot, score | about 1 s | |
| **Total after recording** | **96 s** | **about 69 s** |

- **Keep it plugged in:** on battery in power saver, detection is about 10 times slower.
- **GPU:** make sure YOLO always runs on the GPU, and send frames in batches.
- **Skip work:** do not extract jpg frames during a normal run.
- **Shorter flash search:** `search_window_s` in `configs/capture.yaml` is 90 s. 20 s is enough when the flash is always in the first 10 s.
- **Cloud GPU:** rent one only if the laptop is too slow.

> Opinion: the laptop is fast enough. A cloud GPU would mostly add upload time for 4 big video streams.

### How to add threads to detect_car.py

Threads let the 4 cameras run at the same time instead of one after another. `find_flash.py` already does this, see the `ThreadPoolExecutor` lines in it.

1. Move the loop for one camera into its own function. The code inside stays the same:

   ```python
   def detect_one_camera(cam, video_path, csv_path, weights):
       model = YOLO(weights)          # every thread gets its own model
       cap = cv2.VideoCapture(str(video_path))
       ...                            # the same while loop as now
   ```

2. Replace `for cam_idx in range(1, 5):` with a pool of 4 workers:

   ```python
   from concurrent.futures import ThreadPoolExecutor

   with ThreadPoolExecutor(4) as pool:
       for cam in ["cam1", "cam2", "cam3", "cam4"]:
           pool.submit(detect_one_camera, cam, raw_dir / f"{cam}.mp4",
                       output_dir / f"{cam}.csv", args.weights)
   ```

   `ThreadPoolExecutor(4)` means 4 workers. Each one takes a camera. The `with` block waits until all 4 are done.

3. Check it: run it on a session you already have, then compare the new `detections/camN.csv` with the old ones. They must be exactly the same, `cmp old.csv new.csv` prints nothing when they are.

Things to know:

- **Own model per thread:** one YOLO model used by 4 threads at once can mix up results. 4 models use a bit more GPU memory, the RTX 4050 has enough.
- **Not 4 times faster:** the threads share one GPU and every 4K video still has to be decoded. That is why it goes from 70 s to 43 s, not to 18 s.
- **Errors:** an error inside a thread is easy to miss. Keep what `pool.submit` returns and call `.result()` on it at the end, then an error is shown.
- **Even faster later:** send several frames to YOLO at once (batches), or decode smaller frames.

### Faster detection, measured

Tested on the 1 min live check session, all 4 cameras, 7420 frames:

| Way | Time |
|---|---|
| Now: OpenCV reads 4K, YOLO one frame at a time, cameras one after another | 70.5 s |
| Threads, 4 cameras at once, own model each | 42.8 s |
| 4 separate scripts, ffmpeg + batches each | 37.5 s |
| **4 ffmpeg readers at once, one YOLO model, batches of 32, half precision** | **23.3 s** |

What makes the difference:

- **ffmpeg reads the video, not OpenCV.** ffmpeg uses all CPU cores, OpenCV uses one. Decoding all 4 videos at once takes only 7.7 s with ffmpeg.
- **Shrink the frame while reading:** to 960 x 540. YOLO shrinks it to 512 anyway, so the full 4K frame is wasted work. Multiply the box centre by 3 to get 4K pixels again, so the calibration still fits.
- **Keep every frame:** add `-fps_mode passthrough` to ffmpeg. Without it, ffmpeg evens out the changing frame rate and the frames shift by one.
- **One model, batches:** send 32 frames to YOLO at once. One model for all cameras is faster than 4 models fighting over the GPU.
- **Half precision:** `half=True` makes YOLO use smaller numbers on the GPU, faster with the same result for us.

Checked against the current output: same detections, positions differ by about 3 px (a few mm on the floor). In a few frames of cam2 the fast way picks a different box, fusion drops those as outliers. Check this again before switching.

23.3 s for 1 min of 4 cameras is about 320 frames per second. Live needs 120, so this is more than fast enough for live.

> Opinion: this is the way to go. 3 times faster, and the same pattern (readers in threads, one model, a queue) is exactly what the live version needs.

### Live, with a delay

The laptop is already fast enough for live. With threads it detects about 170 frames per second. 4 cameras at 30 frames per second need 120.

How it would work:

1. One thread per camera reads frames straight from the camera stream, not from a file.
2. Every frame: YOLO, then pixels to metres, right away.
3. Every result goes into one shared queue.
4. Fusion waits about 1 s, so all cameras have sent their part of that moment, then writes the row.
5. The penalty for that row is calculated at once and the live map is redrawn.

The results come about 1 to 2 s behind the car.

Recording and processing then run at the same time. One ffmpeg per camera can do both: save the full video to a file as now, and also send small frames to the detection. So the recording stays the same and the offline pipeline can still run on it afterwards.

What is new work:

- Reading from the stream instead of a file, and a time for every frame.
- The flash: find it in the first seconds of the stream, then start.
- A queue between the threads, and the 1 s wait in fusion.
- A live picture, see section 6.

> Opinion: possible and not very hard, because every step already exists. The work is in connecting them with threads and a queue. Do it after the offline version is clean and has threads. Keep the offline version anyway: it is the check that live gives the same result.

## 5. Laps

- **Finish line tool:** set the start and finish line by clicking on the track picture, saved in `configs/laps.yaml`.
- **Per lap folders:** `laps/lap1/` with its own `fused.csv`, `penalty.csv`, score and picture.
- **Side by side:** one picture with every lap next to each other.
- **Per lap score:** mean penalty, events and time on tape for every lap.
- **Ask for a lap:** for example `--lap 3` shows only lap 3.

> Opinion: easy, because fusion already writes the `lap` column. Big win for the demo.

## 6. Live view

- Watch the car, the lap and the penalty live while it drives.
- **Simple:** a small script that redraws the track map every second.
- **Bigger:** InfluxDB to store the values and Grafana for live dashboards.

> Opinion: start with the simple script. Grafana looks great, but needs a server and a database. Do it later, if live really matters.

## 6b. The physical track

- Number every mat piece, with the ID under it and a small ID and arrow on top.
- Draw a map of all pieces with their IDs, the world origin and the x and y directions.
- Mark where the track sits on the floor, so it is built in exactly the same place again.
- Write the assembly steps: which piece goes where, in what order, and how to check it.
- Take a photo from above when it is done.
- Put it all in `docs/tracks/track2/TRACK2.md`. The template is already there.

> Opinion: important. If the track moves even a few cm, `track.yaml` and the calibration no longer fit. With this, anyone can rebuild it and the calibration stays valid.

## 6c. Control app with buttons

A small web page to control everything, instead of typing commands. Made with **Gradio**, a Python library that turns functions into a page with buttons, in a few lines.

- **Record:** start and stop buttons, a field for notes, the 4 camera pictures live.
- **Flash:** a button to find it, and the 4 flash frames shown to confirm.
- **Run the pipeline:** one button per step and one for everything, with the time each step took.
- **Results:** a tab per step. Fusion: `fused_check.png` and how many cameras saw the car. Penalties: `track_events.png`, the score, the events table, a penalty over time chart, and later one picture and score per lap.
- **Download:** every picture on its own, or one report (PDF or zip) with the pictures, the score and the CSVs attached.
- **Videos:** pick a session and play its 4 videos.
- **Upload and sync:** a button to send a session to the shared storage, and to get one from it.
- **Sessions list:** every run with its date, notes and score.

The buttons only call the scripts that already exist, so the app stays small and every step still works from the terminal.

> Opinion: very good for demos and for the team, nobody has to remember commands. Build it once everything else works, because the buttons need working scripts behind them.

## 7. Clean code and docs

### Clean code

- Go through all code and make it simple: short functions, clear names, no clever tricks.
- Every file starts with a short docstring: what it does, what goes in, what comes out, how to run it.
- Every function gets a docstring of one or two lines.
- Comments explain why, not what. For example why time comes from the flash and not from frame numbers.
- Rewrite the calibration part first, one file at a time. The current outputs are the answer key.
- Bring back the two `config.py` edits from commit `af0e522`.
- Remove the old test and debug scripts in `scripts/` and the branches nobody uses.
- All folders and paths in one place, `config.py`.
- Fix `find_flash.py --set`: it jumps to the frame to get its time, which is wrong with our changing frame rate. Read from the start instead, like in `pipeline.py`.
- More tests: a long run, one camera missing, a car seen by one camera only.

### Docs

- **Everyone documents their own part:** what it does, why it works that way, the inputs and outputs, how to run and check it, and what is still missing. In `docs/<part>/`.
- **How everything runs:** `docs/pipeline/run_the_pipeline_new.md`, kept up to date when a step changes.
- **Setup for a new person:** install, `.env`, the drive, the first run, in one page.
- **The README** in the repo root: what the project is, a picture of the pipeline, links to all docs.
- **Problems and fixes:** a list of things that went wrong and how they were solved, like the battery mode and the changing frame rate.
- **Decisions:** short notes on why we chose things, like the 40 ms grid, the majority vote and the penalty scale. Useful for the final report.

## 8. Reinforcement learning, where the penalty is used

Three ways the penalty can train a car:

- **Learn on the real car, live:** the car drives, gets the penalty as feedback straight away and improves.
- **Learn in a simulator:** build the track from `track.yaml`, train there, then test on the real car. Our recordings check how close the simulator is.
- **Learn from recordings afterwards:** use the recorded runs and their penalties to teach the car offline.

> Opinion: learning live on the real car is slow and risky, and needs the live pipeline first. A simulator plus recordings is the most realistic for us.
>
> The missing piece: to learn from recordings, we also need what the driver did, the steering and the throttle, recorded with the same flash time. Without it we can only score runs, not teach from them. The empty `telemetry` package, now in `history/src/telemetry/`, was meant for it.

### With the RL class cars

The RL class cars have a camera and a Jetson and run a model trained in the DonkeySim simulator (SAC). They have no way to measure how well that model drives on the real track. TAPE can give them that.

- **Score real runs:** penalty per lap, tape touches, lap times and the path, for every run. This is the check of how well the simulator transfers to the real car.
- **Synced logs:** our positions and penalties joined with the car's steering and throttle (its `log.csv`, written when `POLICY_DEBUG` is on) by Unix time. Needs the car and the laptop on the same clock (NTP), or a steering twitch at the start that the cameras see.
- **Episodes on the real track:** cut at every lap and every crash, one CSV per episode with state, reward and a done flag. Built after the run from the full pipeline, no live needed.
- **Later:** a live stop signal when the car leaves the track, more than one car, and docs so the class can run it alone.

> Opinion: this is the best way to continue the project, as part time work for credits (17 credits is about 460 hours). Start from their problem: their models are trained in the simulator and nothing measures them on the real track.

## 9. Useful beyond RL

- **Driver score:** compare drivers and runs, a leaderboard.
- **Automatic referee:** penalties for races, with no person watching the line.
- **Dataset:** recorded runs with positions and penalties, for other projects.

## 10. More ideas

- **Check every run automatically:** a short report after each run that warns when something looks wrong, like a camera with few detections, a big spread between cameras or many unknown rows. The unsure flash is already handled by the one command capture.
- **Settings saved with every run:** copy the configs used (`capture.yaml`, `penalties.yaml`, `laps.yaml`, `track.yaml`) into the run folder, so old results can always be explained, even after the settings change.
- **Version of the code per run:** write the git commit (`git rev-parse HEAD`) into the run folder, so you know which code made which result.
- **Camera health check:** before recording, check all 4 cameras answer and send video, and show one picture of each. Takes seconds.
- **Pre demo check:** one command that checks the drive, `.env`, the cameras, the GPU and the power mode before a demo.
- **Retrain YOLO with new data:** the model was trained on the first sessions. The newer ones (offtrack, the live check, everything after) have other positions and light. Pick the frames where it went wrong, see below, annotate them and train again.

### Finding frames where YOLO went wrong

No need to look at every frame. Fusion already knows:

- a camera that was outvoted by the others, its box was probably wrong
- a camera that saw nothing while the others saw the car in its view
- a low confidence

A small script lists those frames per camera and copies them from `data/processed/<session>/training/all/` to `data/processed/<session>/training/selected/`. Only those get uploaded to Roboflow and annotated.

## 11. Proving the system is reliable

Measuring the real position for every frame is not possible. It is not needed either. A few tests together give strong numbers:

| Test | How | What it proves |
|---|---|---|
| **Known points** | Put the car on the floor points we measured for the calibration (p1 to p13), record a few seconds on each, compare the position from the system with the measured one | Accuracy in cm, the main number |
| **Camera agreement** | Already in every row as `spread_m`, now about 6 cm median | The cameras are consistent with each other, every frame |
| **Repeat** | Run the same session twice | Same files, already checked |
| **On the line** | Drive carefully on the white line, look at `centre_m` | Error plus driver, an upper limit |
| **Penalties by a person** | A person watches one session and writes down every tape touch with its time. Compare with `events.csv` | How many touches the system finds and how many it invents. The strongest proof for the penalties |
| **Timing** | Flash the lights a second time at the end of a run. Both flashes must be the same time apart in all cameras | The sync stays right for the whole run |

> Opinion: known points and penalties by a person are the two to do first. Together they answer "is the position right" and "is the penalty right", which is what Amin and the report need.

## Suggested order

1. Safer runs (1)
2. Laps (5)
3. Speed with threads and GPU (4)
4. Storage with R2 (3)
5. Clean code and docs (7), with checks after every run (10)
6. Reliability tests (11)
7. Live view (6)
8. Telemetry, then RL (8)
