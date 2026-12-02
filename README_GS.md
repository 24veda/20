# GRAMSURAKSHA — Arduino Uno USB build

Rural environmental monitoring prototype for Tamil Nadu and Puducherry.

## Hardware supported
- Arduino Uno R3 over USB serial only, 9600 baud
- DHT11 data on D4
- Analog water-level sensor on A0
- Analog soil-moisture sensor on A1

ESP32, HC-05/Bluetooth, HC-SR04 ultrasonic and MQ-7 are not supported in this build.

## Run locally (Windows)
1. Install Python 3.10+ and Arduino IDE.
2. Install Python dependencies: `python -m pip install -r requirements.txt`.
3. Copy `env.gs.example` to `.env.gs` and set `GS_ADMIN_TOKEN`, `GS_DEVICE_ID`, and `GS_DEVICE_TOKEN`. Keep secrets private.
4. Start backend with `START_SERVER.bat` (or `python gs_stdlib_server.py`).
5. Register the device through the admin-protected `/api/devices/register` endpoint if it is not already registered. Store the returned token securely.
6. Open the Arduino sketch in Arduino IDE, install Adafruit DHT library, select Arduino Uno and upload.
7. Run `START_BRIDGE.bat`, select the COM port, and provide the matching device ID/token and API URL.

## New capabilities
- Persistent per-device calibration API for water, soil and DHT11 offsets.
- Raw ADC and raw DHT readings stored separately from calibrated values.
- 50 proposed coverage locations; district/coordinates are intentionally blank until verified.
- Admin-protected device assignment and alert acknowledgement.
- Dashboard panels for calibration, location registry and alert history.

## Important limitations
This is a prototype, not a certified public warning system. The 50 listed places are proposed locations, not installed stations. A location is not a live station unless an assigned registered device has recently sent data. No real hardware or Render deployment test was possible in the build environment. Calibrate using actual sensor measurements before relying on converted readings. External SMS/WhatsApp delivery requires provider configuration and confirmed delivery.

## Documentation
- `HARDWARE_WIRING_GUIDE.md`
- `CALIBRATION_GUIDE.md`
- `API_DOCUMENTATION.md`
- `RENDER_ARDUINO_GUIDE.md`
- `TEST_REPORT.md`
- `GRAMSURAKSHA_FULL_AUDIT.md`
