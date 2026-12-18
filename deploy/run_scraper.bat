@echo off
rem Runs the scraper once. Used by Windows Task Scheduler.
cd /d "%~dp0.."
set SSL_CERT_FILE=
if not exist logs mkdir logs
.venv\Scripts\python.exe scraper.py >> logs\scraper.log 2>&1
