@echo off
setlocal
cd /d "%~dp0"
if "%GS_API_URL%"=="" set /p GS_API_URL=Backend URL [http://localhost:8000]:
if "%GS_DEVICE_ID%"=="" set /p GS_DEVICE_ID=Device ID:
if "%GS_DEVICE_TOKEN%"=="" set /p GS_DEVICE_TOKEN=Device token:
if "%GS_COM_PORT%"=="" set /p GS_COM_PORT=Arduino COM port (example COM5):
if "%GS_API_URL%"=="" set GS_API_URL=http://localhost:8000
python -m pip show pyserial >nul 2>&1
if errorlevel 1 python -m pip install -r requirements-bridge.txt
python gs_usb_bridge.py --port "%GS_COM_PORT%" --device "%GS_DEVICE_ID%" --token "%GS_DEVICE_TOKEN%" --api "%GS_API_URL%"
pause
