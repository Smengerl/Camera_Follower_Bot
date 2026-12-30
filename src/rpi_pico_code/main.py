"""Start of the program on the Pico: connects the real hardware to the app."""
import random
import time

from app import App
from hardware import Hardware
from link import Link
from remote_logger import get_remote_logger
logger = get_remote_logger(__name__)


def main():
    hw = Hardware()
    app = App(hw, Link(), time, random.randint)

    # two LED flashes to show that the board has booted
    for _ in range(2):
        hw.led(True)
        time.sleep(0.12)
        hw.led(False)
        time.sleep(0.12)

    logger.info("Starting main loop")
    try:
        while True:
            app.tick()
    except Exception as e:
        logger.exception(f"Uncaught exception in main loop: {e}")
    finally:
        logger.info("Main loop ended, relaxing servos")
        app.stop()


if __name__ == "__main__":
    main()
