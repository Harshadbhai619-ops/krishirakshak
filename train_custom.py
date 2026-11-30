"""Train your own animal model (highest accuracy path).

Use this once you have a labelled dataset of YOUR farm's animals.

Fastest way to get a dataset:
  1. Go to universe.roboflow.com and search "monkey detection", "wild boar",
     "farm animal intrusion". Pick a dataset, export in "YOLOv11" format.
  2. It gives you a folder with data.yaml + train/ valid/ test/.
  3. Point DATA below at that data.yaml and run this file.

Then set in config.yaml:
    detection:
      mode: custom
      custom_model: weights/best.pt
"""

from ultralytics import YOLO

DATA = "datasets/farm-animals/data.yaml"   # <- change this
EPOCHS = 60
IMG = 640
MODEL = "yolo26n.pt"                        # n=fast, s=balanced, m=accurate

if __name__ == "__main__":
    model = YOLO(MODEL)
    model.train(
        data=DATA,
        epochs=EPOCHS,
        imgsz=IMG,
        batch=16,
        patience=15,
        project="runs",
        name="krishirakshak",
        # augmentation that matters for outdoor farm footage
        hsv_v=0.5,        # brightness swings (dawn / noon / dusk)
        degrees=8,
        scale=0.5,        # animals at different distances
        fliplr=0.5,
        mosaic=1.0,
    )
    metrics = model.val()
    print("\nmAP50:", metrics.box.map50, " mAP50-95:", metrics.box.map)
    print("Best weights -> runs/krishirakshak/weights/best.pt")
    print("Copy it to weights/best.pt and set mode: custom in config.yaml")
