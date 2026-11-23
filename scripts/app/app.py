"""
Web app for the penalty system, opens in the browser.

    uv run python scripts/app/app.py

Tabs:
    Run       record a new session or run the pipeline on an existing one
    Results   pictures, laps, score, events and downloads of a session
    Live      the live map while the car drives
    Cameras   the 4 cameras live
"""

import csv
import os
import signal
import subprocess
import sys
import tempfile
import threading
import zipfile

import cv2
import gradio as gr
import numpy as np

from penalty_system import config
from penalty_system.capture import session as session_names

sys.path.insert(0, str(config.PROJECT_ROOT))    # so the scripts folder can be imported
from scripts.live import live

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]


# ---------- Results ----------

def list_sessions():
    """All sessions that have results, newest first."""
    sessions = []
    for folder in config.processed_dir().iterdir():
        score_file = folder / "penalties" / "score.txt"
        if score_file.exists():
            sessions.append(folder.name)

    sessions.sort(reverse=True)
    return sessions


def list_recordings():
    """All recorded sessions, newest first."""
    recordings = []
    for folder in config.raw_dir().iterdir():
        if (folder / "session.yaml").exists():
            recordings.append(folder.name)

    recordings.sort(reverse=True)
    return recordings


def list_laps(name):
    """The lap folders of one session: lap0, lap1, lap2 ..."""
    laps_folder = config.processed_dir() / name / "laps"
    laps = []
    if laps_folder.exists():
        for folder in laps_folder.iterdir():
            laps.append(folder.name)

    laps.sort()
    return laps


def make_zip(name):
    """All results of one session in one zip file, without the jpg frames."""
    folder = config.processed_dir() / name
    zip_path = tempfile.gettempdir() + "/" + name + "_results.zip"

    with zipfile.ZipFile(zip_path, "w") as z:
        for path in folder.rglob("*"):
            if "training" in path.parts:
                continue                       # skip the jpg frames, too big
            if path.suffix == ".csv" or path.suffix == ".png" or path.suffix == ".txt":
                z.write(path, path.relative_to(folder))

    return zip_path


def show_session(name):
    """The pictures, score, events, laps and downloads of one session."""
    folder = config.processed_dir() / name

    path_picture = folder / "fused_check.png"
    penalty_picture = folder / "penalties" / "track_events.png"
    laps_picture = folder / "fused_laps.png"

    score = (folder / "penalties" / "score.txt").read_text()

    with open(folder / "penalties" / "events.csv") as f:
        rows = list(csv.reader(f))
    events_header = rows[0]
    events = rows[1:]

    downloads = [                          # the download box needs plain text paths, so str()
        make_zip(name),
        str(folder / "fused.csv"),
        str(folder / "penalties" / "penalty.csv"),
        str(folder / "penalties" / "events.csv"),
        str(folder / "penalties" / "score.txt"),
    ]

    laps = list_laps(name)
    first_lap = None
    if "lap1" in laps:
        first_lap = "lap1"                 # show lap 1 straight away, lap 0 is before the start
    elif len(laps) > 0:
        first_lap = laps[0]
    lap_choice = gr.Dropdown(choices=laps, value=first_lap)
    events_table = gr.Dataframe(value=events, headers=events_header)

    return path_picture, penalty_picture, laps_picture, lap_choice, score, events_table, downloads


def show_lap(name, lap):
    """The path picture of one lap."""
    if not name or not lap:
        return None
    return config.processed_dir() / name / "laps" / lap / "fused_check.png"


def refresh_lists():
    """Look again for sessions, for example after a new run."""
    return gr.Dropdown(choices=list_sessions()), gr.Dropdown(choices=list_recordings())


# ---------- Run ----------

recording = None          # the running recording, so the stop button can stop it


def run_pipeline(name, start_step, overwrite):
    """Run run_all.py on a recorded session and show its step lines as they come."""
    if not name:
        yield "Pick a session first."
        return

    command = [sys.executable, "scripts/run_all.py", "--session", name, "--from", str(int(start_step))]
    if overwrite:
        command.append("--overwrite")

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"         # send every line straight away

    text = ""                             # the lines that are finished
    bars = {}                             # each progress bar, only its newest state
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    for line in process.stdout:
        line = line.replace("\x1b[A", "").rstrip()       # remove the terminal's "line up" codes
        if line == "":
            continue
        if "%|" in line:                                   # a progress bar update
            name = line.split(":")[0]
            bars[name] = line
        else:
            if line.startswith("Done in"):                 # the step is done, its bars stay in the text
                for bar in bars.values():
                    text = text + bar + "\n"
                bars = {}
            if line.startswith("Step"):
                text = text + "\n"
            text = text + line + "\n"
        yield text + "\n".join(bars.values())
    process.wait()

    if process.returncode == 0:
        yield text + "\nFinished. Open the Results tab and press Refresh."
    else:
        yield text + "\nSomething went wrong, see the lines above."


def start_recording(name, notes):
    """Start recording the 4 cameras. The flash and the pipeline come after Stop."""
    global recording
    if recording is not None:
        return "Already recording.", gr.Textbox()

    folder = session_names.next_session_name(config.raw_dir(), name)
    command = [sys.executable, "scripts/capture/run.py", "--folder", folder, "--notes", notes, "--yes"]
    recording = subprocess.Popen(command, stdin=subprocess.DEVNULL)
    return f"Recording {folder}. Flash the lights now, wait 5 s, then drive. Press Stop when done.", folder


def stop_recording(folder):
    """Stop the recording (like pressing Ctrl+C), wait for the flash search, then run the pipeline."""
    global recording
    if recording is None:
        yield "Not recording."
        return

    recording.send_signal(signal.SIGINT)    # run.py stops the cameras cleanly and keeps the videos
    yield f"Stopping and finding the flash in {folder} ..."
    recording.wait()
    ok = recording.returncode == 0
    recording = None

    if not ok:
        yield ("Recording saved, but the flash was not found automatically.\n"
               f"Run this in the terminal and pick it: uv run python scripts/capture/run.py --session {folder}")
        return

    for text in run_pipeline(folder, 2, False):
        yield text


# ---------- Live ----------

live_rows = []                # every live position so far
live_stop = threading.Event()
live_stop.set()               # nothing running at the start


def start_live(name):
    """Start the live map, from the cameras or from a recording played as if live."""
    global live_rows, live_stop
    if not live_stop.is_set():
        return gr.Timer(active=True)          # already running
    live_rows = []
    live_stop = threading.Event()
    session = None
    if name:
        session = name
    threading.Thread(target=live.run_live, args=(session, live_rows, live_stop), daemon=True).start()
    return gr.Timer(active=True)


def stop_live():
    """Stop the live map. The map stays on screen."""
    live_stop.set()
    return gr.Timer(active=False)


def show_live():
    """The live map and one line with time, lap and mean penalty."""
    return live.draw_map(list(live_rows)), live.summary(live_rows)


# ---------- Cameras ----------

latest = {}               # camera -> newest frame, filled by one thread per camera
cameras_started = False


def read_camera(cam, address):
    """Keep reading one camera and keep only its newest frame."""
    while True:
        cap = cv2.VideoCapture(address)
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            latest[cam] = frame
        cap.release()


def start_cameras():
    """Start one reader thread per camera, the small 10 fps stream."""
    global cameras_started
    if not cameras_started:
        cfg = config.load_config()
        user = cfg["camera"]["user"]
        password = os.getenv(cfg["camera"]["password_env"])
        for cam in CAMERAS:
            ip = cfg["cameras"][cam]["ip"]
            address = f"rtsp://{user}:{password}@{ip}:554/h264Preview_01_sub"
            threading.Thread(target=read_camera, args=(cam, address), daemon=True).start()
        cameras_started = True
    return gr.Timer(active=True)


def show_cameras():
    """The 4 newest frames in one 2 x 2 picture."""
    tiles = []
    for cam in CAMERAS:
        if cam in latest:
            tile = cv2.resize(latest[cam], (640, 360))
        else:
            tile = np.zeros((360, 640, 3), np.uint8)          # black until the camera answers
        cv2.putText(tile, cam, (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        tiles.append(tile)

    top = np.hstack([tiles[0], tiles[1]])
    bottom = np.hstack([tiles[2], tiles[3]])
    grid = np.vstack([top, bottom])
    return cv2.cvtColor(grid, cv2.COLOR_BGR2RGB)


# ---------- the page ----------

with gr.Blocks(title="Penalty system") as app:
    gr.Markdown("# Penalty system")

    with gr.Tab("Run"):
        gr.Markdown("### Record a new session")
        with gr.Row():
            new_name = gr.Textbox(label="Name, for example demo")
            new_notes = gr.Textbox(label="Notes, for example 3 laps")
        with gr.Row():
            start_button = gr.Button("Start recording", variant="primary")
            stop_button = gr.Button("Stop and run the pipeline", variant="stop")
        recording_folder = gr.Textbox(label="Session", interactive=False)

        gr.Markdown("### Run the pipeline on a recorded session")
        with gr.Row():
            recorded = gr.Dropdown(list_recordings(), label="Session")
            start_step = gr.Number(value=1, precision=0, label="Start at step (4 = only fusion, pictures, penalties)")
            overwrite = gr.Checkbox(label="Overwrite old results")
        run_button = gr.Button("Run pipeline", variant="primary")

        progress = gr.Textbox(label="Progress", lines=18)

    with gr.Tab("Results"):
        with gr.Row():
            session = gr.Dropdown(list_sessions(), label="Session")
            refresh = gr.Button("Refresh list")

        with gr.Row():
            path_box = gr.Image(label="Car path")
            penalty_box = gr.Image(label="Penalties")
        laps_box = gr.Image(label="All laps side by side")

        with gr.Row():
            lap = gr.Dropdown(label="Pick a lap")
            lap_box = gr.Image(label="This lap")

        with gr.Row():
            score_box = gr.Textbox(label="Score", lines=6)
            events_box = gr.Dataframe(label="Events, every time the car touched the tape")

        downloads_box = gr.File(label="Downloads", file_count="multiple")

    with gr.Tab("Live"):
        live_session = gr.Dropdown(list_recordings(), label="Play a recording as if live (leave empty for the cameras)")
        with gr.Row():
            live_start = gr.Button("Start live", variant="primary")
            live_stop_button = gr.Button("Stop live", variant="stop")
        live_text = gr.Textbox(label="Now")
        live_map = gr.Image(label="Live map, about 1 picture per second")
        live_timer = gr.Timer(1, active=False)

    with gr.Tab("Cameras"):
        cameras_button = gr.Button("Show the cameras", variant="primary")
        cameras_box = gr.Image(label="Live, about 1 picture per second")
        timer = gr.Timer(1, active=False)

    # what happens when you pick or click something
    start_button.click(start_recording, inputs=[new_name, new_notes], outputs=[progress, recording_folder])
    stop_button.click(stop_recording, inputs=recording_folder, outputs=progress)
    run_button.click(run_pipeline, inputs=[recorded, start_step, overwrite], outputs=progress)

    session.change(show_session, inputs=session,
                   outputs=[path_box, penalty_box, laps_box, lap, score_box, events_box, downloads_box])
    lap.change(show_lap, inputs=[session, lap], outputs=lap_box)
    refresh.click(refresh_lists, outputs=[session, recorded])

    live_start.click(start_live, inputs=live_session, outputs=live_timer)
    live_stop_button.click(stop_live, outputs=live_timer)
    live_timer.tick(show_live, outputs=[live_map, live_text])

    cameras_button.click(start_cameras, outputs=timer)
    timer.tick(show_cameras, outputs=cameras_box)


app.launch(allowed_paths=[str(config.processed_dir()), tempfile.gettempdir()])
