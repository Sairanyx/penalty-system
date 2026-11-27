# Presentation plan

Prezi on the big screen in the AIS lab, then the live demo. Start and end with the same thing: the car path being drawn.

## 1. Open with the final product

- No words first, just a video: the dots appearing on the track map as the car drives, green to red.
- After each lap a new per lap picture pops up.
- Then one line: "This is what our system makes from 4 ceiling cameras."

Make the video from a real run: screen record the live map in the Gradio app.

## 2. Team and project

- One slide: who did which part.

| Who | Part |
|---|---|
| Eduard | team lead, environment and integration, calibration, track map, pixels to metres, docs |
| Claudia | training and detection: annotation in Roboflow, YOLO |
| Semen | capture: recording, flash sync, one command capture, cloud storage |
| Shahana | fusion: 40 ms grid, majority vote, laps |
| Hetvi | penalties: scoring, events, per lap score |

- Project title: Autonomous Navigation Penalty System Using Computer Vision.
- Supervisor: Amin Majd.

## 3. The pipeline

Start with the diagram from `docs/pipeline/run_the_pipeline_new.md`, one sentence per box. Then one slide per part:

| Part | On the slide |
|---|---|
| Camera setup and capture | 4 cameras, recording, flash sync |
| Training and detection | Roboflow, YOLO26s, results and graphs |
| Calibration and track map | ChArUco board, 13 floor spots, top view, track map |
| Fusion | 40 ms grid, majority vote, unknown rows, laps |
| Penalties | levels table, drift, events, per lap score |

Each part about 1 to 2 minutes, details go in the report. Each person presents their own part.

For every part:

- how it works, in one or two lines
- libraries used
- input and output
- what was planned, what was dropped and why (plan vs result, see `history/docs/team_plan/`)
- a picture or a short clip of the process

## 4. Accuracy

Before the demo, answer the first question everyone asks: how do you know it is right?

- Car on known floor spots: error in cm.
- A person counting tape touches compared with `events.csv`.

## 5. Live demo

Setup in the AIS lab:

- Big screen split: left the Gradio app, right the terminal.
- Gradio shows the live camera view all the time.
- The terminal shows the pipeline progress with tqdm bars. Big font, readable from the back.

Roles:

| Who | Does |
|---|---|
| Eduard | talks, explains what happens, switches the Prezi slides with the phone |
| Claudia | runs the Gradio app |
| Semen | flashes the lights |
| Shahana | drives the car |
| Hetvi | keeps the backup run ready, explains the penalties when they appear |

Steps:

1. Turn on the system and open the Gradio app, cameras live.
2. Start the run from Gradio, name the session.
3. Flash the lights, drive the laps.
4. Everyone watches the points appear and a new picture per lap, like the opening video.
5. At the end the full run picture and the score. Same as how the presentation started.

Backup: a recorded run in case the cameras or the network fail. Switch to it straight away if anything breaks.

Rehearse the full demo twice in the lab, from turning on the cameras to the final picture.

## 6. End

- Results and accuracy numbers.
- Next steps.
- Future work: use TAPE with the RL class cars. Score their simulator-trained models on the real track, and join our positions and penalties with the car's steering and throttle into episode files for learning from real runs.
- Questions.

## Report

- Hetvi puts the report together and submits it.
- Everyone gives their part: the docs in `docs/<part>/README.md` are the starting point.
- Plan vs result from `history/docs/team_plan/`, accuracy numbers and the next steps go in too.

## Thank you

Remember to thank:

- the AIS lab for letting us set up there
- Amin Majd, our supervisor
- Tommi and Uras for the extra help
