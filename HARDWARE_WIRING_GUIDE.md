# Arduino Uno R3 wiring (USB only)

- DHT11 data → D4; VCC and GND per module specification. A bare 4-pin DHT11 generally needs a pull-up resistor on DATA.
- Water-level sensor analog output → A0; supply and ground per sensor specification.
- Capacitive soil-moisture sensor analog output → A1; supply and ground per module specification.
- Connect Uno to the computer with a USB data cable. USB serial is 9600 baud.

Do not connect Bluetooth, HC-SR04, MQ-7, or ESP32 hardware for this build. Verify sensor voltage/current requirements before powering modules. Calibrate only from actual measurements. The Arduino sends raw ADC values; backend calibration derives water depth and soil percentage.
