"""USB-only entry point for Arduino Uno serial bridge."""
import runpy
if __name__ == "__main__":
    runpy.run_module("gs_bt_bridge", run_name="__main__")
