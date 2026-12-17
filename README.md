# Autonomous Drawing Robot

A pen plotter that receives an image in **RLE** format on an Arduino Mega, uses a webcam to locate an **A4 sheet placed at random** inside a **60 cm diameter circle**, then **draws the image on the sheet** with a pen.

Built by a team of seven students for Start'n'Go 2026.

<p align="center">
  <img src="photos/robot_side_view.jpg" alt="The finished robot in the arena" height="420">
  <img src="photos/pen_carriage_drawing.jpg" alt="Pen carriage drawing an image" height="420">
  <img src="cad/images/vue_ensemble.png" alt="CAD model of the robot" height="420">
</p>

> The finished robot in the arena, the pen carriage drawing an image, and the CAD model. More photos in [`photos/`](photos/).

---

## My role: mechanical design and control

In a team of seven, I was in charge of the **mechanical design (CAD)** and of the **control engineering** of the robot.

### Mechanical design — [cad/](cad/README.md)

- Designed the whole robot as a **parametric CadQuery model** ([`robot_plateau.py`](cad/robot_plateau.py)): every dimension is a parameter, and one run regenerates all STEP parts and laser-cutting drawings.
- Chose a **CoreXY** architecture: both motors are fixed, so the moving carriage stays light.
- Iterated through **5 versions** (v2 → v6) after printing and testing: real GT2 pulley profile, belt tensioners, floating X rods against over-constraint, PMMA base plate in two dovetailed pieces to fit the laser cutter, top plate for the electronics and the camera.

<p align="center">
  <img src="cad/images/vue_chariot_stylo.png" alt="Pen carriage" height="200">
  <img src="cad/images/vue_glissiere_tendeur.png" alt="Belt tensioner" height="200">
  <img src="cad/images/schema_courroies.png" alt="CoreXY belt paths" height="200">
</p>

### Control engineering — [control/README.md](control/README.md)

- Modelled the **CoreXY kinematics** (forward / inverse models, constant Jacobian) and its effect on speed depending on direction.
- Designed a **two-level control scheme** in **Simulink**: high-level inverse velocity control (feedforward + proportional correction, inverse Jacobian) and low-level PI control of each motor.
- Added the **trapezoidal velocity profile** to the Arduino firmware (`calculerProfil`, `positionProfil`) to remove the **overshoot at corners** seen with the first version. The rest of the firmware was written by teammates.
- Result: **3.4 mm maximum tracking error** on the real robot.

<p align="center">
  <img src="control/images/schema_simulink.png" alt="Simulink model of the control loop" width="800">
</p>

## What the robot does

1. The jury sends an RLE image (`width:height:color:n1:n2:...`) to the Arduino Mega over a TTL serial cable.
2. The Mega forwards the image to a **Raspberry Pi**.
3. The Pi turns the image into **strokes** (outlines), simplified with the Ramer-Douglas-Peucker algorithm.
4. The Pi takes a **photo** of the arena, detects the **black circle** (which gives the scale: 60 cm) and then the **white sheet**, even when it is rotated or partly out of frame.
5. It fits the drawing into the largest square that fits inside the sheet and sends the Mega the list of points to draw, in cm.
6. The Mega waits for the button press, **draws**, lifts the pen and returns to its origin.

## Hardware

| Component | Role |
|---|---|
| Arduino Mega + Dynamixel Shield | Real-time motor control, image reception |
| Raspberry Pi | Image processing (RLE → strokes) and vision (OpenCV) |
| USB webcam (1280 × 720) | Photo of the arena, mounted on the robot |
| 2 Dynamixel XL330-M288 servos (ID 1 and 2) | Carriage motion, **CoreXY** kinematics (GT2 belt, 20-tooth pulleys) |
| 1 Dynamixel XL330-M077 servo (ID 3) | Pen up / down (rack and pinion), current-controlled |
| Button (pin 45) + buzzer (pin 48) | Drawing start, sound signals |
| USB-TTL cables | Jury → Mega link (`Serial1`) and Mega ↔ Pi link (`Serial2`) |

## Repository layout

```
.
├── arduino/
│   └── controle_moteur/        Final Mega firmware (reception, CoreXY control, pen, safety checks)
├── control/                    Control engineering documentation (README) and Simulink figures
│   ├── simulink/               Simulink model of the control scheme (high level + motor PI)
│   └── arduino_first_version/  First implementation of the control law on the Mega
├── cad/                        Parametric CAD (CadQuery): STEP parts, laser cutting, top plate, 3D viewer
├── raspberry/                  Pi software (README: how the processing chain works)
│   ├── main.py                 Main Pi program (loop: RLE → photo → coordinates)
│   ├── lancement_arduino.py    Compiles and uploads the Mega firmware from the Pi
│   ├── requirements.txt
│   └── module/
│       ├── gestion_RLE.py        RLE decoding, stroke extraction and ordering, RDP simplification
│       ├── analyse_photo.py      Circle and sheet detection (OpenCV)
│       ├── gestion_coordonee.py  Image → square in the sheet → robot frame, encoding for the Mega
│       ├── calibration.py        Optional camera → robot calibration (homography)
│       ├── gestion_photo.py      Photo capture
│       ├── gestion_serial.py     Serial read / write
│       ├── setup.py              Opens the serial port and the camera (with reconnection)
│       └── constante.py          All Pi-side settings
├── tools/                      Operating scripts and usage guide (README)
├── examples/                   Test images (.png) and their RLE version (.rle)
└── photos/                     Photos of the finished robot
```

The source code (identifiers and comments) is in French, as written during the project.

## Quick start

**On the Raspberry Pi**

```bash
cd raspberry
pip install -r requirements.txt
python3 lancement_arduino.py        # compiles and uploads arduino/controle_moteur (arduino-cli, shield switch on UPLOAD)
python3 main.py                     # or ../tools/relancer.sh to run it in the background with a log
```

**From a computer connected to the Mega's TTL cable (the jury's role)**

```bash
python tools/envoyer_rle.py <port> examples/horses.png      # converts the image to RLE and sends it
python tools/envoyer_rle.py <port> "CROIX 30 30"            # test command
```

The full procedure (carriage start position, pen adjustment, test commands) is in [tools/README.md](tools/README.md).

## Documentation

- [Control engineering](control/README.md): CoreXY model, two-level control, Simulink simulation, Arduino implementation.
- [Mechanical design (CAD)](cad/README.md): architecture, printed parts, laser-cut plate, design versions.
- [How it works](raspberry/README.md): image processing, vision, serial protocol, safety.
- [Usage](tools/README.md): installation, running a drawing, tools.

## Results

- Full chain validated: computer → Mega → Pi → Mega with a real TTL cable.
- Successful drawings: pawn (33 points), horse heads (123 points), maximum measured tracking error **3.4 mm**.
- Large, clean drawings made from high-resolution photos with many pixels.
- Sheet detection checked on real webcam photos taken above the arena.
- Full processing on the Pi in a few seconds (circle search reduced from 26 s to under 1 s on a downscaled image).

## Team

Built by a team of seven students, with work split by field: mechanical design and control engineering (my part), vision and image processing, electronics and programming.
