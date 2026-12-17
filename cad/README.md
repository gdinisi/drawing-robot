# Robot CAD

**Parametric** model of the robot, written in Python with [CadQuery](https://cadquery.readthedocs.io/): every dimension is a parameter at the top of [`robot_plateau.py`](robot_plateau.py). Running the script regenerates all parts (STEP) and laser-cutting drawings (DXF), and checks that no moving part and no belt touches a fixed part.

![Overall view](images/vue_ensemble.png)

**Interactive viewer**: [`viewer/simulation_robot.html`](viewer/simulation_robot.html), to download and open in a browser. It shows the parts, the assembly steps and the carriage motion (an internet connection is needed to load three.js).

## Specifications

| | |
|---|---|
| Kinematics | CoreXY, 2 fixed motors at the back, 2 GT2 6 mm belts at two heights (z = 83 and 95 mm) |
| Pen travel | 600 × 600 mm |
| Base plate | 840 × 840 mm, open in the centre (640 × 640 mm): the frame sits **around** the 60 cm area of the rules, the sheet stays on the table |
| Guiding | Ø 8 mm smooth rods (2 × 743 mm along Y, 2 × 710 mm along X), 8 LM8UU bearings |
| Motors | 2 Dynamixel XL330-M288 (axes), 1 XL330-M077 (pen lift, rack and pinion) |
| Transmission | 3D-printed drive pulleys with a GT2 20-tooth profile (40 mm per turn), 8 idler pulleys |
| Gantry | 2 uprights and a crossbar made of Ø 8 mm rods, about 45 cm above the table: carries the camera and the electronics |
| Manufacturing | PLA parts (3 perimeters, 25 % infill), 10 mm PMMA base plate cut by laser |

## Folder contents

| File / folder | Contents |
|---|---|
| `robot_plateau.py` | Main CadQuery script: parts, assembly, cutting drawings, interference checks, belt lengths |
| `step/` | One part per file, each in its position in the robot; `assemblage_complet.step` = the whole robot |
| `laser_cut/` | Base plate: 2 U-shaped pieces joined by dovetails (1:1 DXF, engraving / holes / cut layers) and a preview |
| `planche_haut.py`, `planche_haut_0311.py`, `top_plate/` | Top plate (02/11 and 03/11 versions), resting on the gantry uprights: carries the Arduino Mega, the Raspberry Pi, the camera and the 5 V power supply. DXF that can be cut in wood or acrylic, plus the corrected upright heads and drive pulleys |
| `images/` | Assembly renders and belt diagram |
| `viewer/` | Interactive 3D viewer of the robot |

## CoreXY principle

![Belt paths](images/schema_courroies.png)

Each motor sits in a back corner, with 2 idler pulleys in each front corner and 2 stacked pulleys on each Y carriage:

- **Belt A** (upper): pen carriage → left Y carriage pulley → motor A (back left) → front left idler → front right idler → right Y carriage pulley → pen carriage.
- **Belt B** (lower): the symmetric path, around motor B (back right).

Displacements: $\Delta A = \Delta y - \Delta x$ and $\Delta B = \Delta y + \Delta x$, hence $\Delta x = (\Delta B - \Delta A)/2$ and $\Delta y = (\Delta A + \Delta B)/2$. This is the kinematic model used by the control (see [control/README.md](../control/README.md)).

## Design points

| Issue | Solution |
|---|---|
| Belt tension | each motor sits on a **tensioner slide**: an M3 screw pulls it backwards, 5 mm of adjustment = 10 mm of belt |
| Over-constrained gantry | on the right side, the X rods **slide** in the Y carriage (Ø 8.4 bore): a lack of parallelism between the Y rods no longer jams the carriage |
| Belt meshing | real GT2 profile on the drive pulleys (0.76 mm deep grooves), belt clamps on the carriage with 0.6 mm teeth |
| Idler pulleys that were braking | contact on the bearing inner ring only (Ø 5.5 shoulder) |
| Lift motor torn off by the pen reaction | cradle with a thicker back wall and 2 M2 × 12 screws |
| Printing tolerances | **test pieces** (`eprouvette_tolerances`, `eprouvette_pince`) to print first to choose the clearances (parameters `LM8_JEU`, `PINCE_CRAN`…) |
| Base plate larger than the laser cutter | plate in 2 U-shaped pieces, dovetail joints covered by the gantry foot and a screwed splice plate |
| Belts | path checked against every fixed and moving part in 9 carriage positions: no contact |
| Wiring | the Dynamixel shield uses the Mega's USB pins: the link with the Pi goes through a USB-TTL cable on `Serial2` |

## Design history

| Version | Date | Main change |
|---|---|---|
| v2 | September | Beam frame |
| v3 | 08/10 | Laser-cut plywood base plate, open in the centre |
| v4 | 12-14/10 | Fixes after review: tensioner slides, motor mounting, bearing shoulders, plate in strips |
| v5 | 19/10 | Printed version: parts screwed directly into the wood, motor A raised |
| **v6** | **21/10** | After the first prints: real GT2 profile, corrected clearances, floating X rods, **PMMA base plate**, Mega and camera mounted on the gantry |
| top plate | 02-03/11 | Plate on the gantry for the Mega, the Pi, the camera and the power supply |

## Regenerating the files

```bash
pip install cadquery ezdxf matplotlib shapely
python robot_plateau.py          # STEP parts, base plate DXF, checks
python planche_haut_0311.py      # top plate DXF
```

Most useful parameters: `LM8_JEU`, `COURSE_TENSION`, `EP_PLAQUE`, `CADRE`, `OUVERTURE`, `TUBE_D`, `STYLO_D`.

## Manufacturing

**Before laser cutting**: check the type of plastic (PMMA yes; **never PVC, Forex or polycarbonate in a laser cutter**), measure its thickness (`EP_PLAQUE`) and the length of the rods.

**Base plate assembly**: fit the 2 U pieces together, tap the 42 holes to M4, screw the parts on with M4 × 12 countersunk screws (splice plates and gantry feet first).

**Mounting an axis motor**: M3 nut in the slide, cable plugged in at the back, motor held by a cable tie passed through the tunnel under the motor, adapter then pulley on the horn, belt clamped in the carriage (one tooth per notch), then tension adjusted until the longest strand sounds low, identically for both belts.

**Power supply**: 5 V / 5 A minimum on the Dynamixel shield terminal block (each XL330 can draw 1.47 A), separate supply for the Pi.

### Main purchases

- PMMA sheet of about 10 mm (850 × 444 and 850 × 430 mm)
- 4 Ø 8 mm smooth rods, 8 LM8UU bearings, 8 GT2 20-tooth idler pulleys (3 mm bore)
- GT2 6 mm belt: 2 × 3.2 m
- M4 × 12 countersunk screws (42) and M2 / M3 hardware (details in `robot_plateau.py`)
- Straight 3-pin JST EH cables: 30-40 cm, 60-70 cm and 1.5-2 m (the cable supplied with the XL330 is too short)
- Recommended option: 2 limit micro-switches (homing)
