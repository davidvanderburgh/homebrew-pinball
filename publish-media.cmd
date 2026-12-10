@echo off
rem Send the Jetsons clips, thumbnails and sounds to the private store. Installed copies sync from it.
cd /d %~dp0
.venv\Scripts\python tools\media\publish.py jetsons %*
pause
