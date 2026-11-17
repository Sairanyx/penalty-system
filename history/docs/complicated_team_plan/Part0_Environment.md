# Part 0 - Development environment

Owner: Eddie (with Part 6).

**Goal:** everyone runs the same code with the same library versions,
from any machine.

---

## 1. What we need, and what solves it

| Need | Solved by |
|------|-----------|
| Code from anywhere | git / GitHub |
| Videos from anywhere | Shared storage (Part 1) |
| **Same library versions for everyone** | Lockfile (uv) now, Docker later |

---

## 2. Options

| Option | How | Pros | Cons |
|--------|-----|------|------|
| **Python venv + lockfile (uv)** | `pyproject.toml` + `uv.lock` in the repo, everyone runs `uv sync` | Same versions for all, quick setup, OpenCV windows work | Does not pin CUDA drivers |
| Docker / Dev Container | Dockerfile in the repo | Identical everywhere incl. system libraries | Learning curve, video windows awkward, GPU setup |
| Conda | Environment file | Handles CUDA / PyTorch well | Slow, frequent version conflicts |

---

## 3. Recommendation

1. **Now: uv + lockfile.** Everyone is on WSL2 Ubuntu, so environments are
   nearly identical already. Covers Parts 1-5.
2. **Later: Docker** for ML training (PyTorch + CUDA is where "works on my
   machine" breaks) and for the final reproducible pipeline.
3. **CI:** GitHub Actions runs tests on every pull request. No Docker needed.

---

## 4. Setup with uv

Base system: Ubuntu 26.04 LTS on WSL2. Keep the repo in the Linux
filesystem (`~/dev/penalty-system`), not under `/mnt/c/`.

```bash
# install uv (once per machine)
curl -LsSf https://astral.sh/uv/install.sh | sh

# once, by one person
uv init
uv add opencv-contrib-python numpy pandas shapely pyyaml matplotlib
git add pyproject.toml uv.lock        # commit both

# everyone else
git pull
uv sync                               # installs exactly the same versions
uv run python scripts/detect.py       # runs inside the project environment
```

Adding a library: `uv add <name>`, commit `pyproject.toml` and `uv.lock`
together in a pull request.

---

## 5. Libraries so far

| Library | Parts |
|---------|-------|
| `opencv-contrib-python` | 1, 2, 3 |
| `numpy` | all |
| `pandas` | 3, 4, 5 |
| `shapely` | 5 |
| `pyyaml` | configs, session logs |
| `matplotlib` | plots, visual checks |
| `pytest` (dev) | tests |

System tools (install with `apt`): `ffmpeg`, `rclone`.

Later, for ML (in Docker): `torch`, `ultralytics` or `rfdetr`.

---

## 6. Deliverables

1. `pyproject.toml` + `uv.lock` in the repo
2. Setup steps in the README, tested by someone who did not write them
3. GitHub Actions running `pytest` on pull requests
4. Later: Dockerfile for ML training and the final pipeline

---

## 7. Open questions

- [ ] Python version (3.12 is a safe choice)
- [ ] Does the lab PC have an NVIDIA GPU for training?
- [ ] Docker Desktop or Docker Engine inside WSL2?
