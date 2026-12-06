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
import html
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

import cv2
import gradio as gr
import numpy as np

from penalty_system import config
from penalty_system.capture import session as session_names
from penalty_system.capture.manual import DARK, _text      # text on a dark box, the same as the flash window

sys.path.insert(0, str(config.PROJECT_ROOT))    # so the scripts folder can be imported
from scripts.live import live

CAMERAS = ["cam1", "cam2", "cam3", "cam4"]
PICTURE_HEIGHT = 480          # every result picture the same height, so the page looks even
LIVE_MAP_BIG = 560            # the live map while the car drives
LIVE_MAP_SMALL = 260          # the live map while the full pipeline runs after it


# ---------- CSS ----------

NAME = "TAPE"                # the name of the system
LOGO = config.PROJECT_ROOT / "assets" / "logo" / "tape_logo_dark_transparent.png"
ICON = config.PROJECT_ROOT / "assets" / "logo" / "tape_icon.png"

# Rajdhani everywhere, the text boxes stay in a fixed width font so the progress bars line up

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;600;700&display=swap');
.gradio-container, .gradio-container * { font-family: 'Rajdhani', sans-serif !important; }
.gradio-container { font-weight: 500; font-size: 17px; zoom: 0.85; }      /* the whole app a bit smaller, like browser zoom 85 % */
h1, h2, h3, button { font-weight: 700 !important; letter-spacing: 0.5px; }
textarea { font-family: 'JetBrains Mono', monospace !important; font-size: 14px !important; }
/* the progress boxes look like the terminal; column-reverse keeps them scrolled to the newest line,
   the text grows to fill the box, so short text still starts at the top */
.terminal { display: flex; flex-direction: column-reverse; overflow-y: auto;
            background: #2B2C2C; border: 1px solid #646868; border-radius: 8px; padding: 12px 16px; }
.gradio-container .terminal pre { font-family: 'JetBrains Mono', monospace !important; font-size: 14px;
                                  color: #FFFFFF; margin: 0 !important; flex: 1 0 auto !important; white-space: pre-wrap; background: none; }
/* pictures start below their label, so the label never covers the picture's own title */
.gradio-container .image-container { padding-top: 34px; }
/* the rows of the events table as wide as its header */
.gradio-container .virtual-body { width: 100% !important; }
/* the small icon in front of each box label in the tape orange */
.gradio-container [data-testid="block-label"] svg, .gradio-container [data-testid="block-label"] span { color: #F38C5C !important; opacity: 1 !important; }
/* the picture icon in an empty box, also orange */
.gradio-container .empty .icon { color: #F38C5C !important; opacity: 1 !important; }
/* download links in the tape orange, not blue */
.gradio-container .file-preview .download a { color: #F38C5C !important; }
.gradio-container .terminal .title { font-family: 'JetBrains Mono', monospace !important; color: #F38C5C; font-weight: 700; }
"""

# The colours of the track itself that are measured from a camera picture

BACKGROUND = "#2B2C2C"       # a darker shade of the grey mats
PANEL = "#444544"            # the dark mats
BORDER = "#646868"           # the grey mats
TEXT = "#FFFFFF"             # white
MUTED = "#DBDFD7"            # the white centre line, for labels
ORANGE = "#F38C5C"           # the orange tape, for buttons and titles


def make_theme():
    """The track's colours for the whole app: grey mats, white line, orange tape.
    Every colour is set for light and dark mode, so it looks the same whatever the browser prefers."""
    colours = {
        "body_background_fill": BACKGROUND,
        "body_text_color": TEXT,
        "body_text_color_subdued": MUTED,
        "background_fill_primary": PANEL,
        "background_fill_secondary": BACKGROUND,
        "block_background_fill": PANEL,
        "block_border_color": BORDER,
        "block_label_background_fill": PANEL,
        "block_label_text_color": MUTED,
        "block_title_text_color": MUTED,
        "border_color_primary": BORDER,
        "input_background_fill": BACKGROUND,
        "button_primary_background_fill": ORANGE,
        "button_primary_background_fill_hover": "#F7A27B",
        "button_primary_text_color": BACKGROUND,
        "button_secondary_background_fill": BORDER,
        "button_secondary_text_color": TEXT,
        "button_cancel_background_fill": "#E4572E",
        "button_cancel_text_color": TEXT,
        "color_accent": ORANGE,
        "color_accent_soft": BORDER,
    }
    theme = gr.themes.Base(primary_hue="orange", font=gr.themes.GoogleFont("Rajdhani"))
    settings = {}
    for name in colours:
        if hasattr(theme, name):
            settings[name] = colours[name]
        if hasattr(theme, name + "_dark"):          # not every colour has a dark mode version
            settings[name + "_dark"] = colours[name]
    return theme.set(**settings)


# ---------- Results ----------

def list_sessions():
    """All sessions that have results, newest first.
    The old results run_all.py kept (<session>_old_<date>_<time>) come right under their session."""
    sessions = []
    old_ones = []
    for folder in config.processed_dir().iterdir():
        if not (folder / "penalties" / "score.txt").exists():
            continue
        if "_old_" in folder.name:
            old_ones.append(folder.name)
        else:
            sessions.append(folder.name)

    sessions.sort(reverse=True)
    old_ones.sort(reverse=True)            # the newest old results first
    in_order = []
    for name in sessions:
        in_order.append(name)
        for old in old_ones:
            if old.startswith(name + "_old_"):
                in_order.append(old)
    return in_order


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
    numbers = []
    if laps_folder.exists():
        for folder in laps_folder.iterdir():
            numbers.append(int(folder.name.replace("lap", "")))

    numbers.sort()                         # by number, so lap10 comes after lap9, not after lap1
    laps = []
    for number in numbers:
        laps.append(f"lap{number}")
    return laps


def make_zip(name):
    """Every file of one session in one zip file, with its folders, without the jpg frames."""
    folder = config.processed_dir() / name
    zip_path = tempfile.gettempdir() + "/" + name + "_results.zip"

    with zipfile.ZipFile(zip_path, "w") as z:
        for path in folder.rglob("*"):
            if "training" in path.relative_to(folder).parts:
                continue                       # skip the jpg frames, too big
            if path.is_file():
                z.write(path, path.relative_to(folder))

    return zip_path


def show_zip(name):
    """Make the zip and show its download box."""
    return gr.File(value=make_zip(name), visible=True)


def picture(path, label):
    """A picture box with this file, or an empty one that says the file is not made yet."""
    if path.exists():
        return gr.Image(value=str(path), label=label)
    return gr.Image(value=None, label=label + " (not made yet)")


def show_session(name):
    """The pictures, score, events, laps and downloads of one session."""
    folder = config.processed_dir() / name

    # car path, from fusion
    path_picture = picture(folder / "fused_check.png", "Car path, whole run")
    path_laps_picture = picture(folder / "fused_laps.png", "Car path, all laps side by side")
    # penalties
    penalty_picture = picture(folder / "penalties" / "track_events.png", "Penalties, whole run")
    penalty_laps_picture = picture(folder / "penalties" / "track_events_laps.png", "Penalties, all laps side by side")
    # live, saved while recording
    live_laps_picture = picture(folder / "live" / "laps.png", "Live, all laps side by side")
    live_all_picture = picture(folder / "live" / "all_laps.png", "Live, all laps on one map")
    # the car drawn to scale
    cars_picture = picture(folder / "penalties" / "track_cars.png", "Car to scale, whole run")

    score = (folder / "penalties" / "score.txt").read_text()

    with open(folder / "penalties" / "events.csv") as f:
        rows = list(csv.reader(f))
    events_header = rows[0]
    events = rows[1:]

    downloads = [                          # the download box needs plain text paths, so str()
        str(folder / "fused.csv"),
        str(folder / "penalties" / "penalty.csv"),
        str(folder / "penalties" / "events.csv"),
        str(folder / "penalties" / "score.txt"),
    ]
    if (folder / "live" / "positions_live.csv").exists():
        downloads.append(str(folder / "live" / "positions_live.csv"))

    laps = list_laps(name)
    first_lap = None
    if len(laps) > 0:
        first_lap = laps[0]                # lap 0 first, the part before the start line
    lap_choice = gr.Dropdown(choices=laps, value=first_lap)
    events_table = gr.Dataframe(value=events, headers=events_header)

    lap_path, lap_penalty, lap_live, lap_score, lap_cars = show_lap(name, first_lap)

    return (path_picture, path_laps_picture, penalty_picture, penalty_laps_picture, score, events_table,
            lap_choice, lap_path, lap_penalty, lap_live, lap_score,
            cars_picture, lap_cars,
            live_laps_picture, live_all_picture, downloads)


def show_lap(name, lap):
    """One lap: its car path, its penalties, its live map, its score and the car to scale."""
    if not name or not lap:
        return None, None, None, "", None
    folder = config.processed_dir() / name
    lap_folder = folder / "laps" / lap
    number = lap.replace("lap", "")        # lap1 -> 1, the live pictures are called lap_1.png

    lap_path = picture(lap_folder / "fused_check.png", "Car path")
    lap_penalty = picture(lap_folder / "track_events.png", "Penalties")
    lap_live = picture(folder / "live" / "laps" / f"lap_{number}.png", "Live")
    lap_score = "Not made yet."
    if (lap_folder / "score.txt").exists():
        lap_score = (lap_folder / "score.txt").read_text()
    lap_cars = picture(lap_folder / "track_cars.png", "Car to scale, this lap")
    return lap_path, lap_penalty, lap_live, lap_score, lap_cars


def refresh_lists():
    """Look again for sessions, for example after a new run."""
    return gr.Dropdown(choices=list_sessions()), gr.Dropdown(choices=list_recordings())


def terminal(text, min_lines, max_lines):
    """The text as a dark box like the terminal, with the step and session lines in orange."""
    lines = []
    for line in html.escape(text).split("\n"):
        if line.startswith("Step ") or line.strip().startswith("Session:"):
            line = '<span class="title">' + line + "</span>"
        lines.append(line)
    size = f"min-height:{min_lines * 1.45}em; max-height:{max_lines * 1.45}em"
    return f'<div class="terminal" style="{size}"><pre>' + "\n".join(lines) + "</pre></div>"


def run_view(text):
    """The Run tab box, always 18 lines high."""
    return terminal(text, 18, 18)


def live_view(text):
    """The Live tab box, 4 lines while live runs, growing to 18 when the pipeline lines come."""
    return terminal(text, 4, 18)


# ---------- Run ----------

recording = None          # the running recording so the stop button can stop it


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
        line = line.replace("\x1b[A", "").rstrip()         # remove the terminal's "line up" codes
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
    yield (f"Stopping and finding the flash in {folder} ...\n"
           "If a camera's flash is unsure, a window will pop up to pick it.")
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
live_session = None           # the session live is showing


def start_live_thread(session, follow):
    """Start live in the background for one session."""
    global live_rows, live_stop, live_session
    live_rows = []
    live_stop = threading.Event()
    live_session = session
    threading.Thread(target=live.run_live, args=(session, follow, live_rows, live_stop), daemon=True).start()


def start_live_recording(name, notes):
    """Record a new session and show it live at the same time."""
    if not live_stop.is_set():
        return "Live is already running.", gr.Textbox(), gr.Timer(active=True), gr.Image()
    text, folder = start_recording(name, notes)
    if not isinstance(folder, str):
        return text, folder, gr.Timer(active=False), gr.Image()          # already recording
    start_live_thread(folder, follow=True)
    return text, folder, gr.Timer(active=True), gr.Image(height=LIVE_MAP_BIG)


def play_as_live(name):
    """Play a finished recording at real speed, as if it was live."""
    if not name:
        return "Pick a recording first.", gr.Timer(active=False), gr.Image()
    if not live_stop.is_set():
        return "Live is already running.", gr.Timer(active=True), gr.Image()
    start_live_thread(name, follow=False)
    text = f"Playing {name} as if live. Waiting for the flash in the video ..."
    return text, gr.Timer(active=True), gr.Image(height=LIVE_MAP_BIG)


def save_live_laps():
    """Save the live lap maps next to the live positions."""
    if live_session is None:
        return
    live.save_pictures(list(live_rows), live_session)


def stop_live(folder):
    """Stop live, keep its lap maps, then stop the recording and run the full pipeline."""
    live_stop.set()
    time.sleep(1)                             # let live finish its last frame
    save_live_laps()
    if recording is None:
        yield "Live stopped. Lap maps saved in the live folder of the session.", gr.Timer(active=False), gr.Image()
        return
    # the pipeline is next: a big text box for its lines, a small map
    yield "Live stopped. Running the full pipeline ...", gr.Timer(active=False), gr.Image(height=LIVE_MAP_SMALL)
    for text in stop_recording(folder):       # the recording, the flash and the full pipeline
        yield text, gr.Timer(active=False), gr.Image()


def refresh_recordings():
    """Look again for recordings, for the Live tab."""
    return gr.Dropdown(choices=list_recordings())


def show_live():
    """The live lap maps and one line with time, lap and mean penalty."""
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
        cv2.rectangle(tile, (0, 0), (120, 48), DARK, -1)        # covers the camera's own name in the corner
        _text(tile, cam, 16, 34, size=0.8)
        tiles.append(tile)

    top = np.hstack([tiles[0], tiles[1]])
    bottom = np.hstack([tiles[2], tiles[3]])
    grid = np.vstack([top, bottom])
    return cv2.cvtColor(grid, cv2.COLOR_BGR2RGB)


# ---------- the page ----------


with gr.Blocks(title=NAME) as app:
    gr.HTML(f'<img src="/gradio_api/file={LOGO}" alt="{NAME}" style="height:80px">')

    with gr.Tabs() as tabs:
        with gr.Tab("Run", id="run") as run_tab:
            gr.Markdown("### 1. Record a new session")
            with gr.Row():
                new_name = gr.Textbox(label="Name, for example demo")
                new_notes = gr.Textbox(label="Notes, for example 3 laps")
                recording_folder = gr.Textbox(label="Recording into", placeholder="filled in by the app after Start", interactive=False)
            with gr.Row():
                start_button = gr.Button("Start recording", variant="primary")
                stop_button = gr.Button("Stop and run the pipeline", variant="stop")

            gr.Markdown("### 2. Or run the pipeline on a recorded session")
            with gr.Row():
                recorded = gr.Dropdown(list_recordings(), value=None, label="Session", scale=2)
                start_step = gr.Number(value=1, precision=0, label="Start at step (4 = only fusion, pictures, penalties)", scale=1)
                overwrite = gr.Checkbox(label="Overwrite old results", scale=1)
            run_button = gr.Button("Run pipeline", variant="primary")

            gr.Markdown("### Progress")
            progress = gr.Textbox(visible=False)            # the plain text, shown in the box below
            progress_view = gr.HTML(run_view(""))

        with gr.Tab("Results", id="results") as results_tab:
            with gr.Row():
                session = gr.Dropdown(list_sessions(), value=None, label="Session", scale=3)
                refresh = gr.Button("Refresh list", scale=1)

            gr.Markdown("### Car path, from fusion")
            with gr.Row():
                path_box = gr.Image(label="Car path, whole run", height=PICTURE_HEIGHT)
                path_laps_box = gr.Image(label="Car path, all laps side by side", height=PICTURE_HEIGHT)

            gr.Markdown("### Penalties")
            with gr.Row():
                penalty_box = gr.Image(label="Penalties, whole run", height=PICTURE_HEIGHT)
                penalty_laps_box = gr.Image(label="Penalties, all laps side by side", height=PICTURE_HEIGHT)
            with gr.Row():
                score_box = gr.Textbox(label="Score", lines=6)
                events_box = gr.Dataframe(label="Events, every time the car touched the tape",
                                          headers=["event", "start_ms", "end_ms", "worst_level", "worst_penalty", "x_m", "y_m", "lap", "tile"],
                                          column_widths=["7%", "12%", "12%", "16%", "13%", "10%", "10%", "8%", "12%"])   # fills the whole box

            gr.Markdown("### One lap")
            lap = gr.Dropdown(label="Pick a lap")
            with gr.Row():
                lap_box = gr.Image(label="Car path", height=PICTURE_HEIGHT)
                lap_penalty_box = gr.Image(label="Penalties", height=PICTURE_HEIGHT)
                lap_live_box = gr.Image(label="Live", height=PICTURE_HEIGHT)
            lap_score_box = gr.Textbox(label="Score of this lap", lines=6)

            gr.Markdown("### Car to scale")
            gr.Markdown("The car drawn every 60 cm in its direction of travel, coloured by penalty. "
                        "The direction comes from the movement, it is not measured.")
            with gr.Row():
                cars_box = gr.Image(label="Car to scale, whole run", height=PICTURE_HEIGHT)
                lap_cars_box = gr.Image(label="Car to scale, this lap", height=PICTURE_HEIGHT)

            gr.Markdown("### Live maps, saved while recording")
            live_laps_box = gr.Image(label="Live, all laps side by side", height=PICTURE_HEIGHT)
            live_all_box = gr.Image(label="Live, all laps on one map", height=PICTURE_HEIGHT)

            gr.Markdown("### Downloads")
            downloads_box = gr.File(label="Files", file_count="multiple")
            zip_button = gr.Button("Download everything as one zip")
            zip_box = gr.File(label="Zip with all results", visible=False)

        with gr.Tab("Live", id="live") as live_tab:
            gr.Markdown("### 1. Record a new session live")
            with gr.Row():
                live_name = gr.Textbox(label="Name, for example demo")
                live_notes = gr.Textbox(label="Notes, for example 3 laps")
                live_folder = gr.Textbox(label="Recording into", placeholder="filled in by the app after Start", interactive=False)
            with gr.Row():
                live_record_button = gr.Button("Start live recording", variant="primary")
                live_stop_button = gr.Button("Stop and run the full pipeline", variant="stop")

            gr.Markdown("### 2. Or play a recording as if live")
            with gr.Row():
                live_recorded = gr.Dropdown(list_recordings(), value=None, label="Recording", scale=3)
                live_play_button = gr.Button("Play as if live", scale=1)

            gr.Markdown("### Live lap maps")
            live_text = gr.Textbox(visible=False)           # the plain text, shown in the box below
            live_text_view = gr.HTML(live_view(""))
            live_map = gr.Image(show_label=False, height=LIVE_MAP_BIG)
            live_timer = gr.Timer(1, active=False)

        with gr.Tab("Cameras", id="cameras") as cameras_tab:
            cameras_button = gr.Button("Show the cameras", variant="primary")
            cameras_box = gr.Image(show_label=False, format="jpeg")       # jpeg is much lighter than png, so it can update often
            timer = gr.Timer(0.2, active=False)                           # 5 pictures per second

    # what happens when you pick or click something
    
    start_button.click(start_recording, inputs=[new_name, new_notes], outputs=[progress, recording_folder])
    stop_button.click(stop_recording, inputs=recording_folder, outputs=progress, show_progress="hidden"
                      ).then(refresh_lists, outputs=[session, recorded])           # the new session in the lists
    run_button.click(run_pipeline, inputs=[recorded, start_step, overwrite], outputs=progress, show_progress="hidden"
                     ).then(refresh_lists, outputs=[session, recorded])

    session.change(show_session, inputs=session,
                   outputs=[path_box, path_laps_box, penalty_box, penalty_laps_box, score_box, events_box,
                            lap, lap_box, lap_penalty_box, lap_live_box, lap_score_box,
                            cars_box, lap_cars_box,
                            live_laps_box, live_all_box, downloads_box])
    lap.input(show_lap, inputs=[session, lap],                            # only when you pick a lap yourself
              outputs=[lap_box, lap_penalty_box, lap_live_box, lap_score_box, lap_cars_box])
    refresh.click(refresh_lists, outputs=[session, recorded])
    zip_button.click(show_zip, inputs=session, outputs=zip_box)
    run_tab.select(refresh_lists, outputs=[session, recorded])          # newest sessions every time a tab opens
    results_tab.select(refresh_lists, outputs=[session, recorded])

    live_record_button.click(start_live_recording, inputs=[live_name, live_notes], outputs=[live_text, live_folder, live_timer, live_map])
    live_play_button.click(play_as_live, inputs=live_recorded, outputs=[live_text, live_timer, live_map])
    live_stop_button.click(stop_live, inputs=live_folder, outputs=[live_text, live_timer, live_map], show_progress="hidden"
                           ).then(refresh_lists, outputs=[session, recorded]
                           ).then(refresh_recordings, outputs=live_recorded)
    live_timer.tick(show_live, outputs=[live_map, live_text], show_progress="hidden")
    progress.change(run_view, inputs=progress, outputs=progress_view, show_progress="hidden")
    live_text.change(live_view, inputs=live_text, outputs=live_text_view, show_progress="hidden")
    live_tab.select(refresh_recordings, outputs=live_recorded)

    cameras_button.click(start_cameras, outputs=timer)
    timer.tick(show_cameras, outputs=cameras_box, show_progress="hidden")       # no loading overlay, so the page stays still


app.launch(theme=make_theme(), css=CSS, favicon_path=str(ICON),
           allowed_paths=[str(config.processed_dir()), tempfile.gettempdir(), str(config.PROJECT_ROOT / "assets")])
