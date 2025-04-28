#!/usr/bin/env python3
import os
import sys
import time
import threading

# Attempt to import lgpio; if not available, we'll fallback to simulation
try:
    import lgpio
except ImportError:
    lgpio = None  # Fake lgpio nếu không cài

# If DOOR_SIMULATION=true in env, or lgpio not available, run in simulation mode
SIMULATION_MODE = os.environ.get('DOOR_SIMULATION', 'false').lower() == 'true' or lgpio is None

class ButtonController:
    def __init__(self, button_pin, door_controller, debounce_time=0.5):
        """
        :param button_pin: BCM GPIO pin number where the button is connected
        :param door_controller: instance with open_door(), close_door(), is_door_open(), is_door_in_transition()
        :param debounce_time: seconds to ignore bounces
        """
        self.button_pin = button_pin
        self.door_controller = door_controller
        self.debounce_time = debounce_time
        self.last_press_time = 0
        self.simulation_mode = SIMULATION_MODE
        self.handle = None
        self.running = False
        self.monitor_thread = None

        if not self.simulation_mode:
            # open the default gpiochip
            self.handle = lgpio.gpiochip_open(0)
            if self.handle < 0:
                print(f"[ERROR] Cannot open gpiochip: {lgpio.error_text(self.handle)}")
                self.simulation_mode = True
            else:
                # claim input with internal pull‑up
                flags = lgpio.SET_PULL_UP  # for pull‑down use SET_PULL_DOWN
                r = lgpio.gpio_claim_input(self.handle, self.button_pin, flags)
                if r < 0:
                    print(f"[ERROR] Cannot claim GPIO{self.button_pin}: {lgpio.error_text(r)}")
                    lgpio.gpiochip_close(self.handle)
                    self.simulation_mode = True

        if self.simulation_mode:
            print(f"[SIM] ButtonController running in simulation mode")
        else:
            print(f"[INFO] ButtonController initialized on GPIO{self.button_pin} with pull‑up")

        # start polling loop (even in hardware mode, since lgpio doesn't have Python interrupts)
        self._setup_polling()

    def _setup_polling(self):
        """Start a background thread that polls the button."""
        self.running = True
        self.monitor_thread = threading.Thread(target=self._button_monitor, daemon=True)
        self.monitor_thread.start()
        print("[INFO] Button polling thread started")

    def _button_monitor(self):
        """Continuously read the button and fire callback on press."""
        prev_state = 1  # pull‑up: HIGH (1) means released

        while self.running:
            try:
                if self.simulation_mode:
                    # simulate a press every 5 seconds
                    if time.time() % 5 < 0.1:
                        self._button_callback(self.button_pin)
                    time.sleep(0.1)
                    continue

                lvl = lgpio.gpio_read(self.handle, self.button_pin)
                # detect falling edge: HIGH→LOW
                if prev_state == 1 and lvl == 0:
                    self._button_callback(self.button_pin)
                prev_state = lvl
                time.sleep(0.05)

            except Exception as e:
                print(f"[WARNING] Error in polling thread: {e}")
                time.sleep(0.1)

    def _button_callback(self, channel):
        """Handle a debounced button press event."""
        now = time.time()
        if now - self.last_press_time < self.debounce_time:
            return
        self.last_press_time = now

        print(f"[INFO] Button pressed on GPIO{channel}")
        dc = self.door_controller

        if not dc:
            print("[WARNING] No door controller available")
            return

        if dc.is_door_open():
            print("[INFO] Door already open, resetting timer")
            if hasattr(dc, 'auto_close_timer') and dc.auto_close_timer:
                dc.auto_close_timer.cancel()
            dc.auto_close_timer = threading.Timer(dc.open_duration, dc.close_door)
            dc.auto_close_timer.start()
            print(f"[INFO] Door will remain open for {dc.open_duration} more seconds")

        elif not dc.is_door_in_transition():
            print("[INFO] Opening door by button press")
            dc.open_door()

        else:
            print("[INFO] Door is in transition, ignoring button press")

    def cleanup(self):
        """Stop polling and release GPIO resources."""
        print("[INFO] Cleaning up ButtonController...")
        self.running = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=1.0)

        if not self.simulation_mode and self.handle is not None:
            lgpio.gpio_free(self.handle, self.button_pin)
            lgpio.gpiochip_close(self.handle)
            print(f"[INFO] GPIO{self.button_pin} released")

if __name__ == "__main__":
    # simple test harness
    class DummyDoor:
        open_duration = 10
        def is_door_open(self): return False
        def is_door_in_transition(self): return False
        def open_door(self): print("[DUMMY] Door open called")
        def close_door(self): print("[DUMMY] Door close called")

    pin = int(os.environ.get('BUTTON_PIN', '17'))
    bc = ButtonController(pin, DummyDoor())
    try:
        print("Press Ctrl+C to exit test.")
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        bc.cleanup()
