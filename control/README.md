# Control engineering

How the pen is made to follow the trajectory: CoreXY model, two-level control designed in Simulink, then implementation on the Arduino Mega and changes after testing.

| File | Contents |
|---|---|
| [`control/simulink/`](simulink/) | Simulink model of the full control loop |
| [`control/arduino_first_version/`](arduino_first_version/commande_jacobienne/commande_jacobienne.ino) | First Arduino implementation (direct transcription of the model) |
| [`arduino/controle_moteur/`](../arduino/controle_moteur/controle_moteur.ino) | Final implementation |

---

## 1. CoreXY model

Two fixed motors (XL330-M288) drive the pen carriage through a single H-shaped GT2 belt. Pulley pitch radius: $r = 6.37$ mm (20 teeth).

| Forward kinematics | Inverse kinematics |
|---|---|
| $x = \frac{r}{2}(\theta_1 + \theta_2)$ | $\theta_1 = (x + y)/r$ |
| $y = \frac{r}{2}(\theta_1 - \theta_2)$ | $\theta_2 = (x - y)/r$ |

The model is **linear**: the Jacobian $J = \frac{r}{2}\begin{pmatrix} 1 & 1 \\ 1 & -1 \end{pmatrix}$ is constant and always invertible (no singularity, unlike a 2R arm), so $\dot\theta = J^{-1}\dot p$.

**Direction-dependent speed.** A move along X or Y uses both motors, a diagonal move uses only one. With motors limited to 80 rpm, the maximum pen speed is **5.3 cm/s along X or Y** and **3.8 cm/s diagonally**. The firmware caps pen-up speed accordingly (`vitesseVide()`).

## 2. Control architecture

| Level | Role | On the robot | In the model |
|---|---|---|---|
| High level (Cartesian) | Turns the trajectory $p_d(t)$ into motor angle setpoints $\theta_d$ | Arduino Mega | Feedforward + P correction, inverse Jacobian, integrator |
| Low level (one loop per motor) | Drives each motor angle to its setpoint | Dynamixel internal loop | PI + first-order motor |

```mermaid
flowchart LR
    G["Trajectory<br/>p_d, v_d"] --> C["v_cmd = v_d + kp (p_d − p)"]
    C --> J["J⁻¹"]
    J -->|θ̇_d| I["∫"]
    I -->|θ_d| E(("−"))
    E --> PID["PI"]
    PID --> M["K / (τs + 1)"]
    M -->|θ| MCD["Forward<br/>kinematics"]
    M --> E
    MCD -->|p| C
```

![Simulink model](images/schema_simulink.png)

**Why two levels?** The pen has to follow a path defined in the plane of the sheet ($x$, $y$), but the only things we can act on are the angles of the two motors. The control is therefore split in two:

- the **high level** works in the sheet's frame: it decides *where each motor should be* at every instant so that the pen follows the drawing;
- the **low level** works on each motor separately: it makes the motor *actually reach* the angle it was given, despite its inertia and friction.

The two levels are cascaded: the output of the high level ($\theta_d$) is the setpoint of the low level. The low level is much faster than the high level, so seen from the high level the motors almost instantly follow their setpoints.

### High level: inverse velocity control

The high level receives the desired trajectory from the trajectory generator: the position $p_d(t)$ and velocity $v_d(t)$ the pen should have. It works in three steps:

1. **Cartesian velocity command.** It computes the velocity the pen should have now. This is the trajectory velocity $v_d$ (feedforward, so the pen moves without waiting for an error to build up), plus a proportional correction $k_p (p_d - p)$ that pulls the pen back towards the path if it drifts away. The actual pen position $p$ is obtained from the measured motor angles through the forward kinematics.
2. **Conversion to motor velocities.** The inverse Jacobian turns this Cartesian velocity into the angular velocities of the two motors.
3. **Integration.** Integrating these velocities gives the angle setpoints $\theta_d$ sent to the low level.

$$
v_{cmd} = v_d + k_p\,(p_d - p), \qquad \dot\theta_d = J^{-1} v_{cmd}, \qquad \theta_d = \int \dot\theta_d\,dt
$$

With a perfect low level, the error obeys $\dot e = -k_p e$: time constant $1/k_p = 67$ ms for $k_p = 15$ s⁻¹.

### Low level: motor position control

The low level is one independent loop per motor. It compares the angle setpoint $\theta_d$ from the high level with the measured angle $\theta$, and a PI controller computes the motor command $u$ from this error:

- the **proportional** term reacts immediately to the error and sets the speed of the response;
- the **integral** term cancels the remaining error, so the motor ends exactly at its setpoint even with friction or a load from the belt.

Each motor is modelled as a first-order system (gain $K$, time constant $\tau$), which gives the following loop:

$$
\frac{\theta(s)}{U(s)} = \frac{K}{1 + \tau s}, \qquad C(s) = P + \frac{I}{s}, \qquad
\frac{\theta}{\theta_d} = \frac{K (P s + I)}{\tau s^2 + (1 + K P)\, s + K I}
$$

| Parameter | Value |
|---|---|
| Motor | $K = 34$, $\tau = 0.11$ s |
| PI | $P = 20$, $I = 15$ |
| High-level gain | $k_p = 15$ s⁻¹ |
| Pulley radius | $r = 0.6$ cm (0.637 cm measured) |

Closed-loop poles: $-6190$ and $-0.75$ s⁻¹. The slow pole is cancelled by the PI zero ($-I/P = -0.75$), so the loop behaves as a very fast first-order system: no overshoot, zero steady-state error.

On the real robot, this loop is not coded by us: it is the position controller built into each Dynamixel motor. The model reproduces it to check, in simulation, that the full cascade follows the trajectory.

## 3. Simulation

The Simulink model chains all the blocks above and plots the pen position ("Dessin Robot" block). Final test trajectory: Lissajous curve $x_d = x_c + 25 \sin(0.5t)$, $y_d = y_c + 20 \sin t$ (cm), over 10 s.

Earlier version of the model (12/10), circular setpoint (radius 0.5, centre (1.2, 0.5)), 30 s: the pen starts from the origin, joins the circle and follows it.

![Simulated circle tracking](images/simulation_dessin_cercle.png)

## 4. Implementation on the Arduino Mega

### First version: the model, block by block

[`commande_jacobienne.ino`](arduino_first_version/commande_jacobienne/commande_jacobienne.ino), sampling period $T_e = 30$ ms:

1. straight-line trajectory at constant speed;
2. read motor angles → forward kinematics → pen position $p$;
3. $v = v_d + k_p (p_d - p)$, $k_p = 15$;
4. inverse Jacobian, then discrete integration $\theta_d \leftarrow \theta_d + \dot\theta_d T_e$;
5. send $\theta_d$ to the Dynamixels (extended position mode, multi-turn).

**Problem:** the pen overshot at every corner. Likely cause: the measured position is delayed (bus reads + 30 ms period), so the correction reacts to an error that is already past and amplifies it.

### Final version

| Change | Effect |
|---|---|
| **Trapezoidal velocity profile** per segment (10 cm/s² pen down, 20 cm/s² pen up) | No velocity step at corners |
| **Direct position setpoint** $\theta_d = J^{-1} p_d(t)$, Cartesian loop removed | Relies on the fast internal motor loop, no bus delay |
| **Measurement used for monitoring only**: stop if deviation > 2 cm for 5 periods | Detects a stalled carriage or skipping belt |
| **Direction-dependent pen-up speed** | Each motor stays below 80 rpm |

**Result on the robot: maximum tracking error of 3.4 mm** (drawings of 33 to 123 points, 4 cm/s pen down).

### Pen control

The pen is moved by a third motor (XL330-M077) through a rack. In position mode, the pressure on the sheet depended on the flatness of the plate. The final version uses **current mode** when the pen is down: constant torque, so constant force on the tip whatever the sheet height. Descent in two steps (start force, then lower approach force), contact detected when the motor stops moving, then a light holding force.

## 5. Conclusions

- The linear CoreXY model and the high/low-level split led straight from Simulink to Arduino code.
- A slow Cartesian loop on top of the fast motor loops degraded tracking; a trapezoidal profile with direct position setpoints is simpler and more accurate.
- **Next steps:** identify $K$ and $\tau$ on the real motor and model bus delay and saturations; calibrate $r$ (drawings are 5 to 10 % too small); add limit switches for homing.
