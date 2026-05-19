# KOOS

Bewegingskwaliteit meten zonder wearable. Lokale inferentie op Raspberry Pi 5 via MoveNet Lightning.

**Kernmetric:** Mobility Age™ — hoe oud beweegt iemand vergeleken met de kalenderleeftijd?

---

## Hardware

| Component | Spec |
|-----------|------|
| SBC | Raspberry Pi 5 4GB |
| Camera | Camera Module 3 NoIR |

---

## Projectstructuur

```
koos/
├── models/                    # movenet_lightning.tflite
├── src/
│   ├── camera/pipeline.py     # Frame capture (OpenCV)
│   ├── inference/movenet.py   # MoveNet Lightning wrapper
│   ├── movement/              # Joint angles, rep counter, Mobility Age™ (later)
│   └── app/                   # Supabase / React Native communicatie (later)
├── tests/
├── scripts/setup_rpi.sh       # RPi installatiescript
├── dag1_test.py               # Skeleton overlay demo
└── requirements.txt
```

---

## Setup op Raspberry Pi 5

```bash
git clone <repo-url> koos
cd koos
bash scripts/setup_rpi.sh
```

Het script:
1. Installeert system dependencies (`libcamera`, `libatlas`, etc.)
2. Maakt een Python venv aan
3. Installeert `tflite-runtime`, `opencv-python-headless`, `numpy`, `supabase`
4. Download het MoveNet Lightning model naar `models/`

---

## Dag 1 — Skeleton overlay

```bash
source venv/bin/activate
python dag1_test.py
```

Opties:

```
--model      Pad naar .tflite model  (default: models/movenet_lightning.tflite)
--camera     Camera device index     (default: 0)
--width      Capture breedte         (default: 640)
--height     Capture hoogte          (default: 480)
--confidence Min. keypoint confidence (default: 0.3)
```

Druk `q` om te stoppen.

**Wat je ziet:**
- 17 groene keypoints op het lichaam
- Cyaan verbindingslijnen (skeleton)
- FPS en keypoint count in de HUD

---

## Dev setup (Mac)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

> Op Mac gebruik je een webcam (index 0). De RPi gebruikt de Camera Module via libcamera.

---

## Roadmap

- [x] Dag 1: Skeleton overlay (live camera + MoveNet)
- [ ] Joint angle berekening
- [ ] Rep counter
- [ ] Symmetrie-analyse
- [ ] Mobility Age™ scoring
- [ ] Supabase integratie
- [ ] React Native app
