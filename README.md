# KrishiRakshak

**AI Crop Protection & Animal Intrusion Alert System**

Watches a farm through a camera, detects intruding animals (monkey, dog, cow, goat, wild boar,
deer, bird…), plays a deterrent sound to scare them off, captures photo evidence, and shows
everything live on a web dashboard.

---

## Run it

### Linux / WSL / macOS

```bash
cd ~/krishirakshak
bash setup.sh
./venv/bin/python app.py
```

Or step by step, if you prefer:

```bash
cd ~/krishirakshak
sudo apt install -y python3-venv python3-full   # Debian/Ubuntu only, one time
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python make_sounds.py
python app.py
```

### Windows (PowerShell / CMD)

```bat
cd krishirakshak
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python make_sounds.py
python app.py
```

Then open **http://localhost:5000**

The first run downloads the model weights automatically (~50 MB). Give it a minute.
To stop: `Ctrl + C`.

### Common setup errors

| Error | Cause | Fix |
|---|---|---|
| `Command 'python' not found` | Debian/Ubuntu only ships `python3` | Use `python3`, or `sudo apt install python-is-python3` |
| `externally-managed-environment` | PEP 668 — you're pip-installing outside a venv | Activate the venv first (`source venv/bin/activate`), then `pip install` |
| `venv\Scripts\activate: command not found` | That's the Windows path | On Linux/Mac use `source venv/bin/activate` |
| `No such file or directory: krishirakshak` | Zip not extracted, or you're in the wrong folder | `unzip krishirakshak.zip && cd krishirakshak` |
| `ensurepip is not available` | `python3-venv` missing | `sudo apt install python3-venv python3-full` |

> **On WSL?** WSL2 cannot see your laptop's webcam without `usbipd` passthrough. Easiest route:
> run the project on Windows directly, **or** keep it in WSL and use your phone as the camera
> (see "Use a phone as the farm camera" below). Everything else works fine in WSL.

---

## What each file does

| File | Purpose |
|---|---|
| `app.py` | Flask server + camera thread + alert pipeline. The entry point. |
| `detector.py` | YOLO wrapper. Three modes, bounding-box drawing. |
| `alarm.py` | Non-blocking deterrent sound playback, per-animal sound mapping. |
| `storage.py` | SQLite event log + snapshot pruning. |
| `config.yaml` | **Everything you tune lives here.** Camera, classes, confidence, cooldown, sounds. |
| `make_sounds.py` | Generates siren / crackers / horn WAVs locally — no downloads. |
| `train_custom.py` | Optional: train on your own dataset for best accuracy. |
| `templates/`, `static/` | The dashboard UI. |

---

## The three detection modes

Set `detection.mode` in `config.yaml`.

**`openvocab`** (default) — YOLO-World. You name the animal in plain English and it detects it.
This is the only mode that handles **monkey**, **wild boar** and **goat** out of the box, because
those are not in the standard COCO class list. Slightly slower, zero training needed.

**`coco`** — standard YOLO26. Very fast, but limited to: bird, cat, dog, horse, sheep, cow,
elephant, bear. No monkey. Use this if your problem is cattle/dogs and you need max FPS.

**`custom`** — your own trained weights. Best accuracy on your actual farm, actual camera angle,
actual lighting. Needs a labelled dataset. Run `train_custom.py`.

> For a college/final-year submission: demo in `openvocab`, and mention `custom` as the
> production path. That combination is what examiners look for.

---

## Dashboard features

- Live annotated camera feed (MJPEG) with bounding boxes, confidence and timestamp
- Red alert banner the moment an animal enters the frame
- Automatic deterrent sound — **different sound per animal** (crackers for monkeys, horn for cattle)
- Snapshot captured and date-stamped on every alert
- Evidence gallery with animal name, confidence, time, and whether the alarm fired
- Counters: today / all-time / currently in frame, plus a 24-hour breakdown by animal
- **Arm / Disarm** toggle, **Alarm ON/OFF**, **Test Siren**, **Stop Sound**, **Clear Log**
- All events persisted in `events.db` (SQLite)

---

## Tuning (config.yaml)

| Problem | Fix |
|---|---|
| Too many false alarms | Raise `confidence` to 0.55, raise `consecutive_frames` to 5 |
| Missing real animals | Lower `confidence` to 0.3 |
| Laggy / low FPS | Raise `frame_skip` to 3–4, or switch `mode` to `coco` |
| Alarm repeats too often | Raise `cooldown_seconds` |
| Want a real firecracker recording | Drop your own `crackers.wav` into `static/sounds/` |

### Use a phone as the farm camera
Install **IP Webcam** (Android), start the server, then set in `config.yaml`:
```yaml
camera:
  source: "http://192.168.1.5:8080/video"
```

### Use a CCTV / IP camera
```yaml
camera:
  source: "rtsp://admin:password@192.168.1.64:554/stream1"
```

---

## Deploying to the actual field

Running on a laptop is fine for the demo. In the field:

1. **Raspberry Pi 5** or **NVIDIA Jetson Orin Nano** + a weatherproof camera.
2. Export the model for speed: `yolo export model=yolo26n.pt format=onnx` (or `ncnn` on Pi).
3. Drive a real siren/strobe instead of laptop speakers — wire a relay module to a GPIO pin and
   trigger it in `alarm.py` alongside the sound.
4. Add SMS/WhatsApp alerts for the farmer (Twilio or the WhatsApp Cloud API) inside
   `Pipeline._handle`, right next to `store.add_event`.

---

## Known limits (be honest about these in your report)

- `openvocab` mode guesses from text prompts — it will occasionally mislabel a goat as a sheep.
  Custom training fixes this.
- Night performance is poor without an IR/night-vision camera.
- Animals habituate to a repeated sound. Randomising which sound plays helps; adding a strobe
  light helps more.
