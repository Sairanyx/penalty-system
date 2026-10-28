# penalty-system - Autonomous Navigation Penalty System

A computer-vision system that tracks a model car on Track 2 using four
slanted cameras and assigns penalties based on the car's position relative
to the track boundaries.

**Processing is offline.** Cameras record to disk and analysis is run afterwards.
Nothing needs to happen in real time, at least version 1.

## Start here

**[docs/team_plan/Team_Plan_Claudia.md](docs/team_plan/Team_Plan_Claudia.md)** - overview: how the system works, the six
parts milestones, open questions.

The main plan is in [docs/team_plan/](docs/team_plan/), the one Claudia made.
[docs/complicated_team_plan/](docs/complicated_team_plan/) is extra info we do
not need for now.

## Development environment

- **Any OS:** Linux, macOS or Windows. uv makes the environment the same
  everywhere.
- **Python 3.12**, managed by **uv** (installs Python too if missing)

### Install uv (once per machine)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh    # Linux / macOS

```powershell
winget install --id astral-sh.uv                    # Windows
```

### Set up the project (after cloning, see the git section below)

```bash
uv sync
```

This creates `.venv/` with Python 3.12 and the exact library versions from
`uv.lock`. Run it again whenever someone changed the libraries (after
`git pull`).

### Using it

| Task | Command |
|------|---------|
| Run a script | `uv run python scripts/my_script.py` |
| Add a library | `uv add <name>`, then commit `pyproject.toml` and `uv.lock` |
| Remove a library | `uv remove <name>`, then commit both files |
| Update after a pull | `uv sync` |

`uv run` uses the project environment automatically, no activating needed.

**Committed:** `pyproject.toml` (which libraries), `uv.lock` (exact
versions), `.python-version` (3.12). **Never committed:** `.venv/`
(gitignored, each machine builds its own).

## Repository layout

```
configs/           YAML configuration - cameras, track geometry, penalty rules
data/              Recordings and derived data (NOT tracked by git)
  incoming/          new videos straight from the cameras
  raw/               organised sessions, never edited
  processed/         frames, CSVs, results - can be regenerated
docs/              Team plan, one doc per part, Track 2 instructions
notebooks/         Exploration and experiments - never part of the pipeline
scripts/           Command-line entry points
src/penalty_system/  Source code, one package per pipeline stage
  capture/           recording, sync, ingest
  calibration/       lens and camera pose, pixel to metres
  detection/         finding the car
  fusion/            combining cameras into one path
  penalty/           track map and penalty rules
  telemetry/         car data (later)
tests/             Tests
pyproject.toml     Python libraries (uv)
uv.lock            Exact library versions (uv)
.python-version    Python 3.12
```

## Working on this repository (git)

### Branches

```
feat/my-thing --+
fix/something --+--> development --(milestones)--> main
docs/notes    --+    daily work                    stable versions
```

| Branch | What it is | Rules |
|--------|------------|-------|
| `main` | Stable versions only (Demo 0, 1, 2, Final). Shown on the GitHub front page. | **Protected.** No direct pushes. Only via a pull request from `development`. |
| `development` | Where everyone's work comes together | Open. Merge your feature branches here. |
| `feat/...`, `fix/...`, `docs/...` | One branch per task | Yours. Delete after merging. |

### First time setup

```bash
git clone https://github.com/Sairanyx/penalty-system.git
cd penalty-system
git checkout development
uv sync
```

No password prompts: log in once with the GitHub CLI (`gh auth login`,
choose HTTPS and "Login with a web browser").

GitHub opens on `main`, but **all work starts from `development`**.

### Every task

1. **Start from the latest `development`:**

   ```bash
   git checkout development
   git pull
   git checkout -b feat/my-thing
   ```

2. **Work, commit, push your branch:**

   ```bash
   git status                              # see what changed
   git add .
   git commit -m "One sentence saying what changed."
   git push -u origin feat/my-thing
   ```

   Commit often. Later pushes on the same branch are just `git push`.

3. **Merge into `development`** with a pull request:
   1. GitHub: **Compare & pull request**
   2. **Set base to `development`** (GitHub picks `main` by default):
      `base: development <- compare: feat/my-thing`
   3. **Create pull request** -> check **Files changed**
   4. Wait for "Checking for the ability to merge" (refresh if needed)
   5. **Merge pull request** -> **Confirm merge** -> **Delete branch**

4. **Update your laptop:**

   ```bash
   git checkout development
   git pull
   git branch -d feat/my-thing
   ```

   Forgot **Delete branch** on GitHub?

   ```bash
   git push origin --delete feat/my-thing
   git fetch --prune
   ```

One task = one branch. Do not reuse old branches.
Branch naming: `feat/` new work, `fix/` bug fixes, `docs/` documentation.

### Releasing to `main`

At a milestone, when `development` works:

1. GitHub -> **Pull requests** -> **New pull request**
2. `base: main <- compare: development`
3. Title, e.g. "Release Demo 1" -> **Create** -> **Merge**
4. **Do not delete `development`.**

### Conflicts

If a pull request says **"This branch has conflicts"**, someone changed the
same lines. Small ones: **Resolve conflicts** button on GitHub. Bigger ones,
on your laptop:

```bash
git checkout feat/my-thing
git pull origin development
# fix the files between <<<<<<< and >>>>>>>, remove the markers
git add .
git commit -m "Resolve conflict with development."
git push
```

Keep branches small and pull `development` often to avoid conflicts.

### Useful commands

| Command | Does |
|---------|------|
| `git status` | What changed, which branch you are on |
| `git branch -a` | All branches, local and on GitHub |
| `git log --oneline -5` | Last 5 commits |
| `git diff` | Exact changes not yet committed |
| `git checkout <file>` | Throw away changes to a file |
| `git fetch --prune` | Refresh the list of branches from GitHub |

### Rules

1. **Never commit video, datasets or model weights.** `data/` is gitignored.
   Recordings live on the external drive and cloud storage (see
   [docs/complicated_team_plan/Part1_Capture.md](docs/complicated_team_plan/Part1_Capture.md)).
2. **Never work directly on `main`.**
3. Commit messages are one sentence.

## Status

Week 1 - meeting with Amin, getting to know each other, research on project.

Week 2 - environment setup, discussion on architecture, camera installation.

Open questions are tracked in [docs/team_plan/Team_Plan_Claudia.md](docs/team_plan/Team_Plan_Claudia.md) and at the end of
each part's doc.
