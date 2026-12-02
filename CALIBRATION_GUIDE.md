# Sensor calibration

Calibration is stored per device in the backend database. Admin routes require `X-Admin-Token`.

1. Obtain actual raw ADC readings with the sensor in the real empty/full or dry/wet reference conditions.
2. Enter `empty_raw`, `full_raw`, and measured `max_depth_cm` for water. Endpoints must differ.
3. Enter `dry_raw` and `wet_raw` for soil. Endpoints must differ.
4. Enter DHT11 offsets only when verified against a suitable reference instrument.
5. Save. Readings are calibrated server-side on ingestion; raw ADC values and raw DHT readings are retained separately.

Calibration endpoints: `GET /api/calibration?device=ID`, `PUT /api/calibration`, `DELETE /api/calibration?device=ID` (FastAPI). Do not use guessed calibration endpoints. Calibration quality depends on measurements from the actual installed sensor and tank/probe.
