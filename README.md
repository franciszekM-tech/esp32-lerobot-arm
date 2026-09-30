# ESP32 Robot Arm — Imitation Learning with LeRobot (ACT)

A 3D-printed 5-servo robot arm controlled by an ESP32 that learned to pick up a block and drop it into a container on its own. I teleoperated the arm with two joysticks to record ~160 demonstrations, then trained an ACT policy with Hugging Face LeRobot locally on my GPU. The trained policy drives the arm from a top-down webcam image.

## Features

- **Joystick teleoperation** — two analog joysticks move the base, shoulder, elbow and wrist; the joystick buttons close and open the gripper.
- **Serial bridge to the PC** — the ESP32 streams its current joint angles about 30 times per second and accepts target angles from the PC, switching between joystick and PC control on command.
- **Data recorder** — a Python script syncs webcam frames (30 fps) with the joint angles and saves every demonstration as an episode, with keys to start/stop, discard, and return the arm to its home pose.
- **LeRobot dataset** — recorded episodes are converted into a `LeRobotDataset` (320×240 video + 5-D state and action).
- **Autonomous mode** — the ACT policy runs in a closed loop at 30 Hz: camera image + joint angles in, target joint angles out to the ESP32.

## Hardware

- 3D-printed arm (base, shoulder, elbow, wrist, gripper)
- ESP32 DevKit V1 (ESP-WROOM-32)
- 5x MG90S micro servos
- 2x analog thumb joysticks with push buttons
- 5V / 4A switching power supply + 5.5/2.1 mm DC jack
- Breadboard and jumper wires
- Logitech 720p USB webcam on a 3D-printed mount, looking down at the workspace
- Wooden base board holding the arm, the camera and the workspace
- PC with an NVIDIA GPU (training and running the policy)

## Wiring diagram

![Wiring diagram](arm_wiring_diagram.png)

The ESP32 drives all five servos directly from GPIO pins (using `ESP32Servo`) and reads both joysticks on its ADC pins. The servos are powered from a separate 5V / 4A supply through the breadboard rail, with its ground tied to the ESP32 ground. The joysticks run on the ESP32's 3.3V. The ESP32 itself is powered over USB, which is also the serial link to the PC.

| Signal | GPIO |
|---|---|
| Base servo | 2 |
| Shoulder servo | 4 |
| Elbow servo | 5 |
| Wrist servo | 18 |
| Gripper servo | 19 |
| Joystick 1 – VRx (shoulder) | 34 |
| Joystick 1 – VRy (base) | 35 |
| Joystick 1 – SW (close gripper) | 32 |
| Joystick 2 – VRx (wrist) | 33 |
| Joystick 2 – VRy (elbow) | 36 (VP) |
| Joystick 2 – SW (open gripper) | 23 |

## Code

| File | Runs on | What it does |
|---|---|---|
| [`esp32_arm.ino`](esp32_arm.ino) | ESP32 | Joystick control, servo output, serial protocol |
| [`nagrywarka_v2.py`](nagrywarka_v2.py) | PC | Recorder — saves webcam frames + joint angles for each episode |
| [`konwerter.py`](konwerter.py) | PC | Converter — turns the recorded episodes into a LeRobot dataset |
| [`uruchom_160ep.py`](uruchom_160ep.py) | PC | Runs the trained ACT policy on the real arm |

(The Python file names are Polish: *nagrywarka* = recorder, *konwerter* = converter, *uruchom* = run.)

Serial protocol (115200 baud, one message per line):

| Direction | Message | Meaning |
|---|---|---|
| ESP32 → PC | `S:base,shoulder,elbow,wrist,gripper` | Current angles in degrees, every ~33 ms |
| PC → ESP32 | `A:base,shoulder,elbow,wrist,gripper` | Target angles in degrees |
| PC → ESP32 | `MODE:AUTO` / `MODE:MANUAL` | PC control / joystick control |

Firmware is built with the Arduino ESP32 core and `ESP32Servo`. The PC side uses Python with `lerobot`, `torch`, `opencv-python` and `pyserial`.

## Training

- **Task:** "pick up the block and put it in the container"
- **Data:** ~160 teleoperated episodes at 30 fps. The top-down camera image is downscaled to 320×240. State = the 5 joint angles, action = the commanded angles of the next frame.
- **Policy:** ACT (ResNet-18 backbone, chunk size 100), 50,000 steps, batch size 16, learning rate 1e-5, trained locally on an NVIDIA GPU (Windows, conda environment). A first model trained on 81 episodes came before the final ~160-episode one.

```
lerobot-train --dataset.repo_id=franc/ramie_klocek --dataset.root=lerobot_dane --dataset.video_backend=pyav --policy.type=act --policy.device=cuda --policy.push_to_hub=false --output_dir=wyniki/act_160ep --job_name=act_160ep --steps=50000 --batch_size=16 --save_freq=20000
```

## Getting started

1. Install the ESP32 board package and the `ESP32Servo` library in the Arduino IDE, then flash `esp32_arm.ino` to the ESP32.
2. Set up a Python environment with LeRobot (`pip install -e ".[training]"` inside the cloned `lerobot` repo) and install `opencv-python` and `pyserial`.
3. Set your serial port (`PORT = "COM3"`) and camera index in the Python scripts.
4. Record demonstrations: `python nagrywarka_v2.py` — **R** home pose, **Space** start/stop recording, **X** discard the episode, **Q** quit. Episodes are saved to `dane/ep_XXXX` (JPG frames + `stan.csv`).
5. Convert them to a LeRobot dataset: `python konwerter.py` (output in `lerobot_dane`).
6. Train the policy with the `lerobot-train` command above.
7. Run it on the arm: `python uruchom_160ep.py` — **A** autonomous mode, **M** back to joysticks, **R** home pose, **Q** quit.

## Demo

![Robot arm photo](arm_photo.jpg)

In almost all (~90%) trials the arm picks up the block on its own and drops it into the container.

A demo video is included in [`arm_demo.mp4`](arm_demo.mp4).
