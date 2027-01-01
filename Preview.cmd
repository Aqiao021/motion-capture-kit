@echo off
cd /d "%~dp0"
python web_studio.py --preview || pause
