#!/bin/sh
cd "$(dirname "$0")/gs_backend" && echo "Starting GRAMSURAKSHA on http://localhost:8000" && exec python3 gs_stdlib_server.py 8000
