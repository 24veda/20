# GRAMSURAKSHA full audit and implementation record

## Source inspected
The uploaded `GRAMSURAKSHA-10-main` archive was unpacked and reviewed. It contains the Python core, FastAPI API, stdlib Render server, alert engine, AI integration, Arduino sketch, serial bridge, static dashboard, Render configuration and tests.

## Baseline issues found
- Arduino sketch described Bluetooth, HC-SR04 and MQ-7 hardware, conflicting with the requested final Uno USB-only configuration.
- ESP32 sketch remained in the source archive.
- Calibration persistence and per-device raw-to-calibrated conversion were absent.
- The 50 proposed monitoring places did not exist as a structured registry.
- Alert acknowledgement fields and API were absent.
- Dashboard did not expose a calibration panel, location registry or acknowledgement workflow.

## Implemented in this build
- Replaced Arduino firmware with USB serial JSON output for DHT11 D4, water A0 and soil A1.
- Removed the obsolete ESP32 sketch and local-only env.gs file from the deliverable.
- Added `gs_usb_bridge.py` entry point and USB-only Windows launcher.
- Added additive database columns for raw ADC and raw DHT values.
- Added persistent calibration settings and conversion for water depth, soil percentage and DHT11 offsets.
- Added 50 proposed locations with district and coordinates left null pending official verification.
- Added location-to-device assignment and recent-device status.
- Added alert acknowledgement persistence and admin-protected APIs in both API server implementations.
- Added dashboard panels for calibration, location registry and alert history.
- Added new tests and operating documentation.

## Important design boundaries
- Proposed locations are not installed stations. No district or coordinates have been invented.
- A device's recent backend contact is not proof that every attached sensor is healthy.
- Analog sensor disconnection is difficult to prove from a single ADC input; firmware treats rail values (<=1 or >=1022) as invalid/null. Confirm this threshold against the exact sensor modules.
- Water/soil calibrated values are only produced when valid calibration exists.
- The project remains a prototype, not a certified public warning system.

## Not verified
- Physical Arduino upload and sensor readings.
- Real tank/probe calibration.
- Actual SMS/WhatsApp delivery.
- Production Render deployment and persistence across service restarts.
- Browser behavior across all supported devices.
- Arduino compiler build (Arduino CLI/toolchain not available in this environment).
