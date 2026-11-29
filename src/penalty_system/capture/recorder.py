"""Record RTSP streams with ffmpeg without re-encoding (-c copy).

One ffmpeg process per camera. While recording the file is Matroska (.mkv):
it survives a crash or a pulled cable. After a clean stop it is remuxed to
.mp4 with -c copy (still no re-encoding).
"""

import json
import logging
import subprocess
import time
from datetime import datetime
from pathlib import Path

log = logging.getLogger("capture")

def video_info(path: str, ffprobe: str = "ffprobe") -> dict:
    """Read codec, size, fps, frame count and duration of a video with ffprobe.

    Missing values are None. Raises RuntimeError if ffprobe fails.
    """
    cmd = [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
           "stream=codec_name,width,height,avg_frame_rate,nb_frames:format=duration",
           "-of", "json", path]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or "ffprobe failed")
    data = json.loads(p.stdout)
    s = (data.get("streams") or [{}])[0]
    n, _, d = (s.get("avg_frame_rate") or "0/1").partition("/")
    fps = float(n) / float(d) if d and float(d) else None
    return {"codec": s.get("codec_name"), "width": s.get("width"), "height": s.get("height"),
            "fps": round(fps, 2) if fps else None,
            "frames": int(s["nb_frames"]) if str(s.get("nb_frames", "")).isdigit() else None,
            "duration_s": round(float(data["format"]["duration"]), 1)
            if (data.get("format") or {}).get("duration") else None}

def iso(ts: float | None) -> str | None:
    """Unix time -> local ISO string with milliseconds and timezone (None stays None)."""
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="milliseconds") if ts else None

class CameraRecorder:
    """Records one RTSP camera into <cam>.mkv with ffmpeg and remuxes it to <cam>.mp4."""
    def __init__(self, cam_id: str, url: str, out_dir: Path, rec_cfg: dict):
        self.cam_id, self.url, self.cfg = cam_id, url, rec_cfg
        self.mkv = out_dir / f"{cam_id}.mkv"
        self.mp4 = out_dir / f"{cam_id}.mp4"
        self.log_path = out_dir / f"{cam_id}_ffmpeg.log"
        self.proc: subprocess.Popen | None = None
        self.start_wall = self.stop_wall = None
        self._log_f = None

    def command(self) -> list[str]:
        """The ffmpeg command line (video only, no re-encoding)."""
        return [self.cfg["ffmpeg"], "-hide_banner", "-loglevel", "warning", "-y",
                "-rtsp_transport", self.cfg["rtsp_transport"], "-i", self.url,
                "-map", "0:v:0", "-c:v", "copy", "-an", str(self.mkv)]

    def start(self) -> None:
        """Start ffmpeg and note the wall-clock start time."""
        self._log_f = open(self.log_path, "w")
        self.start_wall = time.time()
        self.proc = subprocess.Popen(self.command(), stdin=subprocess.PIPE,
                                     stdout=subprocess.DEVNULL, stderr=self._log_f)

    def alive(self) -> bool:
        """True while the ffmpeg process is running."""
        return self.proc is not None and self.proc.poll() is None

    def request_stop(self) -> None:
        """Note the stop time and ask ffmpeg to finish cleanly by sending 'q'."""
        self.stop_wall = time.time()
        if self.alive():
            try:
                self.proc.stdin.write(b"q\n")   
                self.proc.stdin.flush()
            except OSError:
                pass

    def wait(self, timeout: float = 20.0) -> None:
        """Wait for ffmpeg to exit; terminate, then kill, if it does not. Closes the log file."""
        if self.proc is None:
            return
        try:
            self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self._log_f:
            self._log_f.close()

    def log_tail(self, n: int = 5) -> str:
        """Last n lines of the ffmpeg log, for error messages."""
        try:
            return "\n".join(self.log_path.read_text().strip().splitlines()[-n:])
        except OSError:
            return ""

    def remux(self) -> bool:
        """mkv -> mp4, -c copy."""
        if not self.mkv.exists() or self.mkv.stat().st_size == 0:
            log.error("[%s] nothing was recorded", self.cam_id)
            return False
        cmd = [self.cfg["ffmpeg"], "-hide_banner", "-loglevel", "error", "-y",
               "-i", str(self.mkv), "-map", "0:v:0", "-c", "copy"]
        try:
            if video_info(str(self.mkv), self.cfg["ffprobe"])["codec"] == "hevc":
                cmd += ["-tag:v", "hvc1"]   
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            log.error("[%s] cannot read recording: %s", self.cam_id, e)
            return False
        p = subprocess.run(cmd + [str(self.mp4)], capture_output=True, text=True)
        if p.returncode != 0 or not self.mp4.exists():
            log.error("[%s] remux failed: %s", self.cam_id, p.stderr.strip()[-300:])
            return False
        if not self.cfg.get("keep_mkv", False):
            self.mkv.unlink()
        return True

def _writing(r: "CameraRecorder") -> bool:
    """True if the recorder's mkv exists and is not empty (the camera is connected)."""
    return r.mkv.exists() and r.mkv.stat().st_size > 0

def wait_for_data(recorders: list["CameraRecorder"], timeout: float = 30.0) -> list["CameraRecorder"]:
    """Wait until every camera has connected and started writing.

    ffmpeg only creates the output once it receives the stream, so a missing
    file means "not connected yet". Returns the recorders that failed
    (process died, or no data within `timeout` seconds).
    """
    t0 = time.time()
    while time.time() - t0 < timeout:
        if all(_writing(r) or not r.alive() for r in recorders):
            break
        time.sleep(0.2)
    return [r for r in recorders if not (r.alive() and _writing(r))]
