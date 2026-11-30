"""Animal detection engine for KrishiRakshak.

Supports three modes:
  coco      -> pretrained YOLO26, limited to COCO animal classes
  openvocab -> YOLO-World, detects any animal you name in config (monkey, wild boar, ...)
  custom    -> your own fine-tuned weights
"""

import cv2
from ultralytics import YOLO


# Colour per animal for the bounding boxes (BGR)
COLORS = {
    "monkey": (0, 165, 255),
    "dog": (255, 128, 0),
    "cow": (0, 255, 255),
    "goat": (180, 255, 120),
    "wild boar": (0, 0, 255),
    "deer": (200, 120, 255),
    "bird": (255, 255, 0),
    "cat": (255, 0, 200),
}
DEFAULT_COLOR = (0, 220, 120)


class Detection:
    __slots__ = ("label", "confidence", "box")

    def __init__(self, label, confidence, box):
        self.label = label
        self.confidence = float(confidence)
        self.box = tuple(int(v) for v in box)  # x1, y1, x2, y2

    def as_dict(self):
        return {"label": self.label, "confidence": round(self.confidence, 3), "box": list(self.box)}


class AnimalDetector:
    def __init__(self, cfg):
        d = cfg["detection"]
        self.mode = d.get("mode", "coco")
        self.conf = float(d.get("confidence", 0.4))
        self.allowed = None

        if self.mode == "openvocab":
            self.classes = [c.strip() for c in d["openvocab_classes"]]
            self.model = YOLO(d["openvocab_model"])
            self.model.set_classes(self.classes)
        elif self.mode == "custom":
            self.model = YOLO(d["custom_model"])
            self.classes = list(self.model.names.values())
        else:
            self.model = YOLO(d["coco_model"])
            self.classes = list(self.model.names.values())
            self.allowed = {c.strip().lower() for c in d["coco_classes"]}

        print(f"[detector] mode={self.mode} classes={self.classes}")

    def detect(self, frame):
        """Return a list of Detection objects for one BGR frame."""
        results = self.model.predict(frame, conf=self.conf, verbose=False)
        out = []
        if not results:
            return out

        r = results[0]
        if r.boxes is None:
            return out

        names = r.names
        for box in r.boxes:
            label = names[int(box.cls[0])].lower()
            if self.allowed is not None and label not in self.allowed:
                continue
            xyxy = box.xyxy[0].tolist()
            out.append(Detection(label, box.conf[0], xyxy))
        return out


def draw(frame, detections):
    """Draw boxes + labels onto a copy-free frame (modifies in place)."""
    for det in detections:
        x1, y1, x2, y2 = det.box
        color = COLORS.get(det.label, DEFAULT_COLOR)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        text = f"{det.label.upper()} {det.confidence * 100:.0f}%"
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(frame, (x1, y1 - th - 10), (x1 + tw + 8, y1), color, -1)
        cv2.putText(frame, text, (x1 + 4, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 20, 20), 2)
    return frame
