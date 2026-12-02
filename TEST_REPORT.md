# Test report

## Automated tests
- Existing project tests plus new feature tests: **52 passed**.
- Python `compileall`: passed (exit code 0).
- Inline JavaScript syntax checks with Node.js: 30 script blocks checked, all passed.
- Browser notification UI added; permission is requested only after the user clicks the enable button. New unacknowledged alerts notify within the current page session.
- Local stdlib API smoke test: `/api/health` returned service status; `/api/locations` returned 50 records; authenticated calibration POST persisted and returned settings.
- Calibration unit smoke test: water conversion, soil conversion, DHT offsets, and raw-value retention verified.

## Not tested
- Arduino firmware compilation/upload: Arduino CLI / AVR compiler unavailable.
- Physical sensor operation, wiring, analog rail threshold, and real calibration.
- Live Render deployment.
- Real SMS/WhatsApp delivery.
- Multi-user browser notification behavior.

## Notes
The automated tests validate software behavior only. Passing tests do not certify the physical sensor installation or disaster-warning accuracy.
