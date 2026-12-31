
# Camera Follower Bot

[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](#)
[![3D Printing](https://img.shields.io/badge/3D_printing-STL-green)](#)
[![License](https://img.shields.io/badge/license-CC%20BY--SA%204.0-blue)](http://creativecommons.org/licenses/by-sa/4.0/)

## Table of Contents
- [Project Overview](#project-overview)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Hardware Requirements](#hardware-requirements)
- [Usage](#usage)
- [Options](#options)
- [3D view](#3d-view)
- [Logging](#logging)
- [Development](#development)
- [Contributing](#contributing)
- [License](#license)
- [Authors](#authors)

## Project Overview

Camera Follower Bot is a lightweight, real-time camera tracking system that detects faces and poses, then drives a microcontroller via serial communication to physically track them. This project is a robust, testable, and scriptable rework of the original "camera follower robot" project by Will Cogley (https://willcogley.notion.site/).

It is designed for hobbyists and developers who want to build a camera-based tracking robot using Python, MediaPipe, OpenCV, and a microcontroller such as the Raspberry Pi Pico running MicroPython.

<p align="center">
  <img src="./hardware.png" alt="Architecture: webcam on the robot, face detection on the host, commands over serial to the MicroPython robot" width="75%">
</p>

## Features

- Real-time camera processing using MediaPipe / OpenCV
- Simple CLI for running and configuring the processor
- Reconnect/backoff logic for serial communication with Raspberry Pi running the robot
- Displaying of robot logs on computer preview window
- Advanced logging system with configurable log levels and output destinations
- Unit tests and pytest configuration
- Migrated to new MediaPipe APIs
- Helper scripts to setup venv, run tests, and run the processor


## Prerequisites

- Python 3.8 or newer on host computer
- Micro Python on microcontroller

## Hardware Requirements

- Camera follower robot mechanics (Will Cogley's design or similiar)
- Raspberry Pi Pico or similar microcontroller running MicroPython to control the robot, connected via serial port to receive commands
- Webcam connected to host computer mounted on robot and controlled by its eye movement


## Usage

1. Create the virtual environment and install dependencies (scripted):

```bash
./scripts/setup.sh
```

2. Download the MediaPipe BlazeFace TFLite model and place it into `models/`.
   See `models/README.txt` for instructions and an example filename (`blaze_face_short_range.tflite`).


3. Run tests (uses the repo venv python):

```bash
./scripts/test.sh
```

4. Connect a microcontroller running MicroPython via USB and upload the whole content of `src/rpi_pico_code/` to the device, including the folder `behaviour/`. `main.py` starts automatically and replaces an older `main.py` (the former `follower_bot.py`); `follower_bot.py` and `input_reader.py` can be deleted from the device. The code uses the `logging` package from [micropython-lib](https://github.com/micropython/micropython-lib); install it on the device if your firmware does not include it. Reboot the microcontroller and leave it connected to your computer. Update the robot and the computer together: if one speaks an older protocol, every line is refused with the warning `Invalid input data`.

   How the robot moves (dead zones, neck delay and speed, blink timing, looking away and idle glances, servo limits) is set in `src/rpi_pico_code/behaviour/tuning.py`.

   What the robot does by itself:
   - No face for 3 s: it looks around.
   - Connection to the computer ends (program closed or cable pulled): it falls asleep and releases the servos. A new connection wakes it. While connected it never sleeps.
   - Switched on without a computer: it looks around and falls asleep after 5 minutes. Switching it off and on starts over.
   - HOLD switch: servo test, which also stops when a connection ends.

5. Run the camera processor on your computer and point it to the model file:

```bash
./scripts/run_camera.sh --model-path models/blaze_face_short_range.tflite
```

6. Check if the camera preview window opens and the computer connects to the microcontroller (visible when you see the microcontroller's output). If this fails, adapt your settings/parameters (see below)

## Options

Running the `scripts/run_camera.sh` script you can pass the following parameters:

- `--model-path` Path to a TFLite model file (default: /models/blaze_face_short_range.tflite)
- `--serial-port` Serial device path (default: /dev/cu.usbmodem101)
- `--baud` Serial baud rate (default: 115200)
- `--camera-id` Camera device id for OpenCV (default: 0)
- `--camera-fov` Horizontal field of view of the camera in degrees (default: 60, not measured). The computer turns pixels into degrees with it; if the eyes move too far, lower it, if they lag behind, raise it.
- `--simulate [mouse|script|webcam]` Run against a simulated robot instead of the serial port. With `mouse` (default) or `script` no camera and no face model are needed: `./scripts/run_camera.sh --simulate`, then move the mouse in the window. The frame shows what the robot's camera covers, the space bar pulls and plugs the cable. With `webcam` the face found by your webcam is used.
- `--view3d [ZIP]` Simulation with the robot in 3D in the browser, see below
- `--sim-neck-ratio`, `--sim-delay` Simulation only: degrees of gaze per degree of neck servo instead of the measured mechanics, and camera delay in seconds (default 0.15, not measured)
- `--rotate180` / `--no-rotate180` Rotate camera image by 180 degrees (default: enabled)
- `--flip` / `--no-flip` Flip camera image horizontally (default: enabled)
- `--log-level` Set logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL; default: INFO)
- `--log-file` Path to log file (default: stdout only)

## 3D view

Shows the simulated robot as it is built: the printed parts, the six MG90S servos, gear and linkages.

1. The printed parts are Will Cogley's [Person Tracking Eye Mechanism and Bot](https://www.printables.com/model/1390782) (CC BY-NC-SA 4.0, therefore not part of this repository). Download its files and save the zip as `models/robot.zip`.
2. Start it, no camera and no face model needed:

```bash
./scripts/run_camera.sh --view3d
```

The browser opens, and the usual simulation window stays: move the mouse there to move the face. Drag to turn the view, shift-drag to move it, scroll to zoom. `--simulate script` or `webcam` work as well.

The sliders change the values of `tuning.py` in the running simulation. "save to tuning.py" writes them into the file; upload it to the robot to use them there.

How close this is to the real robot:
- Joint positions and linkages are measured from the print files (`sim/kinematics.py`). The eyes turn one degree per servo degree, the neck turns 28/38 and tilts about half a degree (the robot counts in degrees of view and converts with these in `behaviour/mechanics.py`). Both upper lids open equally far and come down when the eyes look down. The eyes move only 15 degrees up and down, more would put a lid in front of the camera; the head takes the rest.
- The face is not seen while a lid of the camera eye is in the way, so blinking and looking far up or down show.
- Servo speeds and accelerations are estimates (`sim/servo.py`). Backlash and the head sagging under its weight are not simulated.
- The robot assumes that the picture of a movement reaches it 0.15 s later (`CAMERA_DELAY_MS` in `tuning.py`), and the simulation uses the same. Neither is measured.
- Assumed, not checked on a robot: `neck_ver` 90 is the pose of the print files (head leaning back 20 degrees), and `lid_left` is the lid you see on the left. The lower lids have no linkage in the files and are placed so that the eye closes.

## Logging

The application uses Python's built-in `logging` library for all log output. You can control the logging behavior using command-line arguments.

Any log from the robot is forwarded to the logger on the host machine.

The logging system provides different log levels:
- **DEBUG**: Detailed information for diagnosing problems (e.g., serial communication details)
- **INFO**: Confirmation that things are working as expected (default)
- **WARNING**: Indication that something unexpected happened, but the application is still working
- **ERROR**: A serious problem that prevented a function from completing
- **CRITICAL**: A very serious error that may prevent the application from continuing


## Development

- The package lives under `src/camera_follower_bot`: `vision.py` (camera and face detection), `link.py` (serial connection), `preview.py` (everything on screen), `app.py` (the loop joining them), `sim/` (simulated robot: `mock_robot.py` runs the robot's program, `servo.py` and `kinematics.py` move it, `view3d.py` draws it). Tests live in `tests/` and `pytest.ini` adds `src` to PYTHONPATH.
- `./scripts/motion_report.py` prints how the simulated robot moves (overshoot, settle time, head share and more), to compare before and after a change.
- The test image `tests/testimage.png` is AI-generated. It shows no real person.
- To run tests using the venv python explicitly:

```bash
.venv/bin/python -m pytest
```

- To run the main module directly (developer use):

```bash
.venv/bin/python -m camera_follower_bot.run_camera
```

## Contributing

Contributions are welcome.  
See `CONTRIBUTING.md` for details and follow the `CODE_OF_CONDUCT.md` when contributing.


## License

This project is licensed under the Creative Commons Attribution-ShareAlike 4.0 International License (CC BY-SA 4.0) — see `LICENSE.txt` for details or visit http://creativecommons.org/licenses/by-sa/4.0/

## Authors

- Simon Gerlach <https://github.com/Smenger>
