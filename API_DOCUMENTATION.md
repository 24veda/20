# GRAMSURAKSHA API additions

All endpoints are served by the existing backend. Administrative writes require `X-Admin-Token`.

- `GET /api/locations` — proposed registry and device status. Coordinates and districts remain null unless verified and entered.
- `GET /api/calibration?device=DEVICE_ID` — saved settings.
- `PUT /api/calibration` (FastAPI) or `POST /api/calibration` (stdlib Render server) — admin-only; JSON `{ "device_id": "...", "settings": {"water":{"empty_raw":800,"full_raw":250,"max_depth_cm":30},"soil":{"dry_raw":800,"wet_raw":300},"dht11":{"temperature_offset_c":0,"humidity_offset_pct":0}}}`.
- `DELETE /api/calibration?device=DEVICE_ID` — admin-only reset (FastAPI server).
- `POST /api/locations/assign` — admin-only; JSON `{ "location_id": 1, "device_id": "..." }`.
- `POST /api/alerts/{alert_id}/ack` — admin-only acknowledgement.

The stdlib server also supports calibration reset through `POST /api/calibration/reset` with `{ "device_id": "..." }`.
