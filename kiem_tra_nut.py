#!/usr/bin/env python3
import lgpio
import time
import sys

# --- Configuration ---
GPIO_PIN = 17         # BCM pin
POLL_INTERVAL = 0.1   # seconds between reads

def main():
    # Open gpiochip0
    handle = lgpio.gpiochip_open(0)
    if handle < 0:
        print(f"[ERROR] Could not open gpiochip: {lgpio.error_text(handle)}")
        sys.exit(1)

    # Claim GPIO_PIN as input with internal pull‑up
    flags = lgpio.SET_PULL_UP       # for pull‑down use lgpio.SET_PULL_DOWN
    r = lgpio.gpio_claim_input(handle, GPIO_PIN, flags)
    if r < 0:
        print(f"[ERROR] Could not claim GPIO{GPIO_PIN}: {lgpio.error_text(r)}")
        lgpio.gpiochip_close(handle)
        sys.exit(1)

    print(f"Testing button on GPIO{GPIO_PIN} (pull-up). Press Ctrl+C to exit.")
    last_state = None

    try:
        while True:
            lvl = lgpio.gpio_read(handle, GPIO_PIN)
            # pull‑up: HIGH (1) = released, LOW (0) = pressed
            state = "PRESSED" if lvl == 0 else "RELEASED"
            if state != last_state:
                timestamp = time.strftime("%H:%M:%S")
                print(f"[{timestamp}] Button {state}")
                last_state = state
            time.sleep(POLL_INTERVAL)
    except KeyboardInterrupt:
        pass
    finally:
        # Release and close
        lgpio.gpio_free(handle, GPIO_PIN)
        lgpio.gpiochip_close(handle)
        print("Exiting program.")

if __name__ == "__main__":
    main()
