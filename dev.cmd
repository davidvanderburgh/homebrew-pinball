@echo off
rem Boot the Jetsons on this PC with its dev console. Close the display window to end it.
cd /d %~dp0
.venv\Scripts\python tools\dev.py jetsons %*
