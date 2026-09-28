# ID24 - Autonomous Navigation Penalty System

A computer-vision system that tracks a model car on Track 2 using four
slanted cameras and assigns penalties based on the car's position relative
to the track boundaries.

**Processing is offline.** Cameras record to disk and analysis is run afterwards.
Nothing needs to happen in real time, at least version 1.

## Start here

**[docs/PLAN.md](docs/PLAN.md)** - overview: how the system works, the six
parts and who owns them, milestones, open questions.

Each part has its own doc in [docs/](docs/) (`Part0_Environment.md` to
`Part6_Integration.md`).

## Development environment

- **Ubuntu 26.04 LTS** (via WSL2 on Windows)
- Python 3.x  ?

```bash
git clone https://github.com/Sairanyx/id24-racecar.git
cd id24-racecar
```

## Repository layout

```
configs/     YAML configuration - cameras, track geometry, penalty rules
data/        Recordings and derived data (NOT tracked by git)
docs/        Plan, one doc per part, Track 2 instructions
notebooks/   Exploration only - never part of the pipeline
scripts/     Command-line entry points
src/id24/    Source code, one package per pipeline stage
tests/       Tests
```

## Working on this repository

`main` is protected. Pushing directly to `main` is blocked. All work goes
through a branch and a pull request, which you can merge yourself.

### Every change

1. Start from the latest `main` and make a branch:

   ```bash
   git checkout main
   git pull
   git checkout -b feat/my-thing
   ```

2. Work, then commit and push the branch:

   ```bash
   git add .
   git commit -m "One sentence saying what changed."
   git push -u origin feat/my-thing
   ```

3. On GitHub: **Compare & pull request** -> check your changes in the
   **Files changed** tab -> **Merge pull request** -> **Delete branch**.

4. Update your laptop:

   ```bash
   git checkout main
   git pull
   git branch -d feat/my-thing
   ```

One task = one branch. Do not reuse old branches.

Branch naming: `feat/` new work, `fix/` bug fixes, `docs/` documentation.

### Conflicts

If the pull request says **"This branch has conflicts"**, `main` changed in
the same lines. Small ones: **Resolve conflicts** button on GitHub. Bigger
ones, on your laptop:

```bash
git checkout feat/my-thing
git pull origin main
# fix the files between <<<<<<< and >>>>>>>, remove the markers
git add .
git commit -m "Resolve conflict with main."
git push
```

Keep branches small and pull `main` often to avoid conflicts.

### Rules

1. **Never commit video, datasets or model weights.** `data/` is gitignored.
   Recordings live on the external drive and cloud storage (see
   [docs/Part1_Capture.md](docs/Part1_Capture.md)).
2. Commit messages are one sentence.

## Status

Week 1 - meeting with Amin, getting to know each other, research on project.

Week 2 - environment setup, discussion on architecture, camera installation.

Open questions are tracked in [docs/PLAN.md](docs/PLAN.md) and at the end of
each part's doc.
