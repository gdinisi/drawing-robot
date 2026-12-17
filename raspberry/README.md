# How it works (Raspberry Pi software)

This page covers the software chain from the received image to the list of points sent to the motors. Kinematics, motor control and pen control are described in [control/README.md](../control/README.md).

```
 Jury (PC)               Arduino Mega                     Raspberry Pi
 RLE image ──Serial1──►  forwards the image ──Serial2──►  RLE → strokes → photo → sheet → points
                         draws the points    ◄──────────  "<pen>:x,y:x,y:..."
```

The Mega handles real time (motors, pen, safety); the Pi does the heavy computation.

## Image → strokes (`gestion_RLE.py`)

- The RLE string is checked (total length, size ≤ 256 × 256); a corrupted string is rejected immediately.
- Filled areas are reduced to their outlines, which are traced into strokes.
- Strokes are ordered by nearest neighbour and merged when they touch, to limit pen-up moves.
- Each stroke is simplified with Ramer-Douglas-Peucker (0.8 px tolerance).

## Finding the sheet (`analyse_photo.py`)

- The black circle is found by a Hough transform on a downscaled photo; its known 60 cm diameter gives the scale.
- The sheet is the largest white area. It is rebuilt as an exact 21 × 29.7 cm rectangle, even when one side is out of frame.
- The drawing is placed in the largest square that fits inside the sheet, with a 2 cm margin.
- Since the camera is attached to the robot, a shift of the circle in the photo is used to correct the robot position.

## Pi → Mega protocol

One line of text: `1:12.30,8.50:0:14.10,8.50:...`, where `1` / `0` mean pen up / down and `x,y` are in cm from the origin. Lines starting with `#` are diagnostics from the Mega; lines starting with `!` are settings commands from the Pi.

## Safety

- Emergency stop if the carriage deviates by more than 2 cm from its setpoint (stalled carriage, skipping belt).
- Motor torque checked before each drawing.
- Automatic reconnection of the serial cable and the webcam on the Pi.
