# Render + Arduino Uno USB bridge

## Architecture
Arduino Uno R3 --USB serial--> Windows/Linux PC bridge --HTTPS--> Render backend.

The PC must remain powered on with the bridge running for new USB readings to reach Render. The Uno itself has no network connection.

## Render
1. Push the project to a private/public Git repository as appropriate.
2. Create the Render web service from the repository.
3. Keep the existing `render.yaml` commands: `pip install -r requirements.txt` and `python gs_stdlib_server.py`.
4. Set `GS_ADMIN_TOKEN` to a strong secret.
5. Set `GS_DEVICE_ID` and `GS_DEVICE_TOKEN` to the registered device identity and secret token.
6. Configure AI and alert provider secrets only if you intend to use those integrations.
7. Verify `/api/health` after deployment.

## Local Arduino bridge
1. Install the Adafruit DHT sensor library in Arduino IDE.
2. Wire DHT11 D4, water sensor A0, soil sensor A1, and connect Uno by USB.
3. Upload `arduino_uno_gramsuraksha.ino`.
4. On Windows run `START_BRIDGE.bat`; on Linux use `python gs_usb_bridge.py --port /dev/ttyACM0 --device DEVICE_ID --token DEVICE_TOKEN --api https://YOUR-RENDER-SERVICE.onrender.com`.
5. Select the correct serial port. Close Arduino Serial Monitor before starting the bridge.

## Safety
A live device requires recent valid backend readings. Missing/stale sensor data must not be treated as normal conditions. This prototype is not a certified public warning system. Verify calibration and test the complete physical setup before operational use.
