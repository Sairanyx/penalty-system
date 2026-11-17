# Part 6 - Integration, evaluation and lead

Owner: Eddie (also Part 0, team lead, helps on Detection).

**Goal:** the parts run as one system, we know how well it works, and we
have a demo.

---

## 1. The job

- **A. Integration** - one command runs everything
- **B. Evaluation** - how good is it, in numbers
- **C. Demo and lead** - what we show, keeping the team on track
- **D. Help on Detection** - it is the biggest part

---

## A. Integration

### Pipeline

Each part reads files and writes files. Part 6 chains them:

```
raw/<session>/cam*.mp4
   | Part 3  detect   -> processed/<session>/detections/cam1.csv ... cam4.csv
   | Part 4  fuse     -> processed/<session>/trajectory.csv
   | Part 5  score    -> processed/<session>/events.csv, laps.csv
   | Part 6  report   -> processed/<session>/report/  (plots, overlay video)
```

Code lives in the existing packages under `src/penalty_system/` (`detection`,
`fusion`, `penalty`, ...).

### One command

A small Python script (`argparse`):

```bash
uv run python scripts/run.py --session 2026-10-02_s01                # everything
uv run python scripts/run.py --session 2026-10-02_s01 --from score   # re-score only
```

Skip a stage if its output already exists. Detection takes minutes,
scoring takes seconds - so changing a penalty value re-scores every
session almost instantly.

### File formats

The CSV formats in Parts 3, 4 and 5 are the agreements between people.
Changing one = pull request that the neighbouring part agrees to.

### Tests

- Small `pytest` tests per part with fake data where the answer is known
  (e.g. footprint half on the tape = touch)
- **Fake session:** invent a path with touches and crosses at known places,
  write fake detection / trajectory CSVs, run fusion and scoring, check the
  penalties match. Tests everything after detection without any video.
- GitHub Actions runs the tests on every pull request (Part 0)

---

## B. Evaluation

### Component numbers (from each part)

| Part | Number |
|------|--------|
| 2 Calibration | Error on held-out floor points (cm) |
| 3 Detection | Detection rate, pixel error |
| 4 Fusion | Spread between cameras (cm) |

### Main result: does it penalise like a human?

1. A person watches test laps and writes down every touch and cross
   (spreadsheet: session, lap, time, type, where)
2. Compare with the system's `events.csv`
3. Report:
   - how many real incidents the system caught
   - how many penalties it gave that were not real
   - score difference per lap, system vs human

### Staged tests

Place the car by hand: fully inside, one wheel just on the tape, on the
edge, fully outside. Record a few seconds each. Exact ground truth - shows
how close to the line the system is still reliable.

Plus **scripted laps**: expected penalties written down before driving.

### Lighting and speed

Record a few sessions in different lighting and at different speeds.
Same numbers as above, compared.

### Keep it honest

- Pick test sessions at the start. Do not tune on them.
- Report failures too - "misses touches under 1 cm" is a result.

---

## C. Demo and lead

### Demo

- **Overlay video** - camera view, car footprint drawn in, green / yellow /
  red by state, penalty counter (`cv2.VideoWriter`)
- **Top-down map** with the path and events (Part 5 plot)
- **Lap table** - touches, crosses, score

### Milestones

| Demo | What works |
|------|------------|
| 0 | Fake session through fusion and scoring |
| 1 | One real camera + ArUco -> real penalties |
| 2 | All four cameras, fused, accuracy number |
| Final | Evaluation results, overlay video, report |

### Keeping the team on track

- Task board on GitHub Projects (one issue per task)
- Every pull request reviewed by one other person
- Answers from Amin go into the open questions in `PLAN.md` or the part's doc
- Short weekly check: which milestone are we at, what is blocking?
- Collect plots and numbers from each part for the final report

---

## D. Help on Detection

Detection is the largest part. Split so the owner of Part 3 keeps the
detector itself, and Part 6 takes the supporting work:

| Task | Why it fits Part 6 |
|------|--------------------|
| Overlay / visualisation video | Needed for the demo anyway |
| CVAT setup (runs in Docker) | Environment work, like Part 0 |
| ArUco auto-labelling script | Uses the pipeline outputs |
| Docker for ML training | Part 0 |
| Event annotations for evaluation | Part 6 evaluation |
| Labelling sessions | Everyone helps, Part 6 organises |

Timing: Part 6 is light early and heavy at the end, Detection is heavy in
the middle. Help on Detection mainly in the middle weeks, then move to
integration and evaluation.

---

## Libraries and tools

| Tool | Used for |
|------|----------|
| `argparse` | `scripts/run.py` |
| **pytest** | Tests, fake session |
| **GitHub Actions** | Tests on every pull request |
| **OpenCV** `VideoWriter` | Overlay video |
| **pandas** | Comparing events, results tables |
| **Matplotlib** | Report plots |
| GitHub Projects | Task board |

---

## Deliverables

1. Part 0 - environment, CI
2. `scripts/run.py` running all stages
3. Fake session test
4. Evaluation - results table, human comparison, staged tests
5. Overlay video and demo
6. Task board, open questions, final report

---

## Open questions

- [ ] What does Amin expect in the final report / presentation?
- [ ] Who annotates events for evaluation (ideally two people)?
- [ ] Which sessions are the test set?
