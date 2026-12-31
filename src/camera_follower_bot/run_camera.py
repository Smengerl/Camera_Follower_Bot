#!/usr/bin/env python3
"""Run the camera processor with configurable options via CLI.

This script uses argparse to configure:
 - serial port device
 - baud rate
 - model path
 - camera id
 - --simulate to run against a simulated robot (face from the mouse, a script or the webcam)

Builds the camera, the detector and the link from the options and hands them to app.run().
"""
import argparse
import sys
import os

MODEL_PATH = os.path.join(os.path.dirname(__file__), "../../models/blaze_face_short_range.tflite")
ROBOT_FILES = os.path.join(os.path.dirname(__file__), "../../models/robot.zip")

## Logger is now set up after parsing CLI args in main()
logger = None


def build_parser():
    p = argparse.ArgumentParser(description='Run Camera Follower with configurable options')
    p.add_argument('--serial-port', help='Serial device path')
    p.add_argument('--baud', type=int, help='Serial baud rate')
    p.add_argument('--model-path', default=MODEL_PATH, help='Path to the MediaPipe TFLite model')
    p.add_argument('--camera-id', type=int, default=0, help='Camera device id (integer passed to OpenCV)')
    p.add_argument('--simulate', nargs='?', const='mouse', choices=['mouse', 'script', 'webcam'],
                   help='Run against a simulated robot; the face comes from the mouse (default), a script or the webcam')
    p.add_argument('--camera-fov', type=float, default=60.0,
                   help='Horizontal field of view of the camera in degrees (default: 60, not measured)')
    p.add_argument('--sim-neck-ratio', type=float,
                   help='Simulation: degrees of gaze per degree of neck, instead of the measured mechanics')
    p.add_argument('--view3d', nargs='?', const=ROBOT_FILES, metavar='ZIP',
                   help='Simulation with a 3D view in the browser; ZIP with the print files (default: models/robot.zip)')
    p.add_argument('--sim-delay', type=float, default=0.15,
                   help='Simulation: camera delay in seconds (default: 0.15, not measured)')
    p.add_argument('--rotate180', dest='rotate180', default=True, action='store_true', help='Rotate camera image by 180 degrees (default: enabled)')
    p.add_argument('--no-rotate180', dest='rotate180', action='store_false', help='Do not rotate camera image by 180 degrees')
    p.add_argument('--flip', dest='flip', default=True, action='store_true', help='Flip camera image horizontally (default: enabled)')
    p.add_argument('--no-flip', dest='flip', action='store_false', help='Do not flip camera image horizontally')
    p.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'], help='Set logging level')
    p.add_argument('--log-file', help='Path to log file (default: stdout only)')
    return p


def open_view3d(path):
    """Start the 3D view and open it in the browser."""
    if not os.path.isfile(path):
        sys.exit(f"Print files not found: {path}\nDownload 'STL/CAD' of Will Cogley's "
                 "'Person Tracking Eye Mechanism and Bot' and put the zip there (see README).")
    import webbrowser
    from camera_follower_bot.sim.view3d import View3D
    view = View3D(path)
    logger.info("3D view: %s", view.url)
    webbrowser.open(view.url)
    return view


def validate_model_path(path: str):
    """Validate that the TFLite model exists and provide helpful instructions if not.

    If the model file is missing, log guidance where to obtain compatible
    MediaPipe BlazeFace models and exit the program with a non-zero code.
    """
    if not path:
        if logger:
            logger.error("MODEL_PATH is empty.")
        print_help_for_models()
        sys.exit(2)

    if not os.path.isfile(path):
        if logger:
            logger.error(f"Face model not found at: {path}")
        print_help_for_models()
        sys.exit(2)


def print_help_for_models():
    print("\nHow to obtain a compatible MediaPipe face detection model:")
    print(" - Use MediaPipe BlazeFace TFLite models (short/long range as needed).")
    print(" - Example sources:")
    print("     * https://github.com/google/mediapipe (search for blaze_face tflite assets)")
    print("     * Prebuilt TFLite files sometimes live on model zips or sample repos")
    print(" - Place the .tflite file locally and pass its path via --model-path or set MODEL_PATH.")
    print(" - If you use `run_camera.py`, pass --model-path /path/to/blaze_face_short_range.tflite")
    print("")


def check_dependencies():
    missing = []
    try:
        import cv2  # noqa: F401
    except Exception:
        missing.append('opencv-python')
    try:
        import mediapipe  # noqa: F401
    except Exception:
        missing.append('mediapipe')
    try:
        import numpy  # noqa: F401
    except Exception:
        missing.append('numpy')
    try:
        import serial  # noqa: F401
    except Exception:
        missing.append('pyserial')

    if missing:
        if logger:
            logger.error('Missing required Python packages: %s', ', '.join(missing))
        print('\nMissing required Python packages:')
        for pkg in missing:
            print(' -', pkg)
        print('\nInstall dependencies with:')
        print('  pip install -r requirements.txt')
        print('\nOr install missing packages directly, for example:')
        print('  pip install ' + ' '.join(missing))
        print('\nIf you need a ready set of pinned versions, see requirements.txt in this repo.')
        sys.exit(3)


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(argv)

    # Setup logging with CLI args
    import logging
    from camera_follower_bot import logging_config
    log_level_str = args.log_level.upper() if args.log_level else None
    log_file = args.log_file
    level_map = {
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARNING": logging.WARNING,
        "ERROR": logging.ERROR,
        "CRITICAL": logging.CRITICAL,
    }
    if log_level_str is None:
        log_level = logging_config.DEFAULT_LOG_LEVEL
    else:
        log_level = level_map.get(log_level_str, logging_config.DEFAULT_LOG_LEVEL)
    # Reconfigure logger
    global logger
    logger = logging_config.setup_logging(__name__, level=log_level, log_file=log_file)

    # Quick dependency check before importing heavy modules.
    check_dependencies()

    if args.view3d and not args.simulate:
        args.simulate = 'mouse'
    view = None
    if args.simulate:
        from camera_follower_bot.sim import kinematics, loop
        from camera_follower_bot.sim.world import World
        if args.sim_neck_ratio is None:
            world = World(delay_s=args.sim_delay, mechanics=kinematics.gaze, sees=kinematics.camera_sees)
        else:
            world = World(neck_ratio=args.sim_neck_ratio, delay_s=args.sim_delay)
        if args.view3d:
            view = open_view3d(args.view3d)
        if args.simulate != 'webcam':
            # no camera and no face model needed
            loop.run(args.simulate, world, loop.simulated_manager(logger=logger), view)
            return

    # Import here so CLI parsing works quickly even if heavy deps are missing
    from camera_follower_bot import app, vision
    from camera_follower_bot.link import SerialManager

    validate_model_path(args.model_path)

    if args.simulate == 'webcam':
        link = loop.simulated_manager(logger, webcam_world=world)
        link.view = view
    else:
        # Only forward options that were actually given so SerialManager's own
        # defaults apply for the rest.
        options = {name: value for name, value in (("port", args.serial_port), ("baud", args.baud))
                   if value is not None}
        logger.info("Serial options: %s", options or "defaults")
        link = SerialManager(logger_instance=logger, **options)

    app.run(link, vision.make_face_detector(args.model_path), vision.open_camera(args.camera_id),
            rotate=args.rotate180, flip=args.flip, fov_deg=args.camera_fov)


if __name__ == '__main__':
    main()
