@echo off
cd /d "%~dp0"
echo DEMO ONLY - synthetic RSSI, NOT measured Bluetooth data.
".venv\Scripts\python.exe" app.py --demo --port 8767
pause
