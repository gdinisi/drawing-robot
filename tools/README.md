# Usage

Installation, running a drawing and operating scripts.

## Installation

**Raspberry Pi** (Raspberry Pi OS):

```bash
git clone <this repository> ~/Desktop/robot
cd ~/Desktop/robot/raspberry
pip install -r requirements.txt
cp ../tools/*.sh ~ && chmod +x ~/*.sh
```

**Arduino Mega**: install the `DynamixelShield` library, then run `python3 lancement_arduino.py` from the Pi (shield switch on `UPLOAD` during the upload, then back on `DYNAMIXEL`).

To start the robot program when the Pi boots, add `@reboot ~/relancer.sh` to the `crontab`.

## Running a drawing

1. With the motors unpowered, place the carriage at the top left, 1 cm from the end stop. **This position becomes the origin** when the motors are powered.
2. Power the motors (5 V supply on the shield) and the Pi (5.1 V / 3 A).
3. Start the program on the Pi: `~/relancer.sh` (log in `~/main.log`).
4. Adjust the pen height: `~/reglage.sh`.
5. Place an A4 sheet in the circle, send the image from a computer, and press the button at the beep.

## Tools (`tools/`)

| Script | Role |
|---|---|
| `relancer.sh [mega]` | Restarts the Pi program in the background (and the Mega with `mega`) |
| `reglage.sh [s]` | Lowers the pen at the circle centre for a few seconds so it can be adjusted in its holder |
| `appui.sh <hold> [start] [approach]` | Sets the pen forces (mA), stored in the Mega's EEPROM |
| `envoyer_rle.py <port> <image or command>` | Run on a computer: plays the jury's role and sends an image to the Mega |

Instead of an image, `envoyer_rle.py` can send test commands: `ALLER x y` (move pen up), `CROIX x y` (draw a 2 cm cross), `REGLAGE [s]`, `CALIBRATION`.

## Settings

All parameters are grouped at the top of two files:

- Pi side: [`raspberry/module/constante.py`](../raspberry/module/constante.py) (circle position, margins, camera);
- Mega side: [`arduino/controle_moteur/controle_moteur.ino`](../arduino/controle_moteur/controle_moteur.ino) (motor IDs, speeds, accelerations, pen forces, safety threshold).

## Known limitations

- No limit switches: the origin depends on where the carriage is at power-up.
- At most 800 points per drawing.
- Drawings come out 5 to 10 % smaller than expected (pulley radius not calibrated).
