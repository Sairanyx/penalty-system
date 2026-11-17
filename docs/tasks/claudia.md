# Training and detection

## 1. Model graphs

- Get the training graphs from Roboflow: loss, precision, recall, mAP over the epochs.
- Make a few clear graphs and the key numbers for the report.
- Save them in `docs/training/images/`.

## 2. Different light

- Record short sessions with the lights on, off and dimmed.
- Cut frames with `run.py --session <session> --from extract --fps 3`, they go to `data/processed/<session>/training/all/`.
- Annotate them in Roboflow, retrain YOLO.
- Compare the new model with the current `models/weights.pt`: precision, recall, mAP, and how many frames `detect_car.py` finds the car in.
- Keep the better one as `models/weights.pt`.

## 3. Docs

Fill in `docs/training/README.md` and `docs/detection/README.md`, so someone else could repeat your work:

- which data, how many frames, which sessions
- how you annotated (classes, box rules)
- Roboflow settings: model YOLO26s, image size 512, epochs, augmentations
- results and graphs
- how to run detection and what `detections/camN.csv` contains

## Done when

- graphs in `docs/training/images/`
- light test done and compared
- both READMEs filled in
