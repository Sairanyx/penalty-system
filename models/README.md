# Models

`weights.pt`: the YOLO26s model that finds the RC car in every frame (one class: car).
Trained in Roboflow on frames from our own recordings and image size 512: precision 1.00, recall 0.99.
Used by `scripts/detection/detect_car.py` and the live map. To try another model: `--weights <path>`.
Details: [docs/detection](../docs/detection/README.md). Trained with Ultralytics YOLO so the model is under AGPL-3.0 like the project.
