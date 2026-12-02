# Deployment guide

The repository Render configuration starts `gs_stdlib_server.py`. Set secrets in Render Environment, not in source files:
- `GS_ADMIN_TOKEN` — strong private admin token.
- `GS_DEVICE_ID` — registered Arduino device ID.
- `GS_DEVICE_TOKEN` — device token (at least 16 characters).
- `GS_DB` — optional database path; configure a persistent disk/path if the host plan supports it.
- `GROQ_API_KEY` — optional AI integration key.
- `GS_ALERTS_ENABLED` — leave disabled until recipients consent and provider credentials are configured.

After deployment, check `/api/health`, register or bootstrap the device, configure its calibration from measured raw values, and connect the PC USB bridge to the deployed HTTPS URL.

A local filesystem database may be ephemeral on hosted free services. Configure durable storage before relying on persisted records across redeploys.
