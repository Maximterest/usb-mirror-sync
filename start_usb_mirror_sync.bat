@echo off
cd /d "C:\Users\maxim\usb-mirror-sync"
set PYTHONPATH=C:\Users\maxim\usb-mirror-sync
"C:\Users\maxim\.pyenv\pyenv-win\versions\3.12.5\pythonw.exe" "C:\Users\maxim\usb-mirror-sync\usb_mirror_sync\__main__.py" >> "C:\Users\maxim\usb-mirror-sync\startup_log.txt" 2>&1
