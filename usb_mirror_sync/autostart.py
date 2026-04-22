import subprocess
import sys
from pathlib import Path

TASK_NAME = "USBMirrorSync"
PROJECT_DIR = Path(__file__).parent.parent
MAIN_SCRIPT = PROJECT_DIR / "usb_mirror_sync" / "__main__.py"
BAT_FILE = PROJECT_DIR / "start_usb_mirror_sync.bat"
VBS_FILE = PROJECT_DIR / "run_hidden.vbs"
WSCRIPT_EXE = r"C:\Windows\System32\wscript.exe"


def _pythonw_exe():
    return Path(sys.executable).parent / "pythonw.exe"


def _write_bat():
    bat_content = f"""@echo off
cd /d "{PROJECT_DIR}"
set PYTHONPATH={PROJECT_DIR}
"{_pythonw_exe()}" "{MAIN_SCRIPT}" >> "{PROJECT_DIR}\\startup_log.txt" 2>&1
"""
    BAT_FILE.write_text(bat_content, encoding="utf-8")
    print(f"  Launcher written: {BAT_FILE}")
    return BAT_FILE


def _write_vbs():
    vbs_content = f"""Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "{BAT_FILE}", 0, False
"""
    VBS_FILE.write_text(vbs_content, encoding="utf-8")
    print(f"  Launcher written: {VBS_FILE}")
    return VBS_FILE


def install():
    _write_bat()
    vbs = _write_vbs()
    cmd = [
        "schtasks",
        "/Create",
        "/F",
        "/TN",
        TASK_NAME,
        "/TR",
        f'"{WSCRIPT_EXE}" "{vbs}"',
        "/SC",
        "ONLOGON",
        "/RL",
        "HIGHEST",
        "/DELAY",
        "0000:15",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print(f"✅  Task '{TASK_NAME}' installed successfully.")
    else:
        print(f"❌  Failed to install task:\n{result.stderr}")


def remove():
    cmd = ["schtasks", "/Delete", "/F", "/TN", TASK_NAME]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print(f"✅  Task '{TASK_NAME}' removed.")
    else:
        print(f"❌  Failed to remove task:\n{result.stderr}")


def status():
    cmd = ["schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST", "V"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print(result.stdout)
    else:
        print(f"Task '{TASK_NAME}' not found.")

    log = PROJECT_DIR / "startup_log.txt"
    if log.exists():
        content = log.read_text(encoding="utf-8", errors="replace").strip()
        if content:
            print(f"\n---  Last startup log ({log})  ---")
            print(content)
        else:
            print(f"\nStartup log is empty (no crashes so far): {log}")
    else:
        print(f"\nNo starup log yet (created on first task run): {log}")


def run():
    cmd = ["schtasks", "/Run", "/TN", TASK_NAME]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print(
            f"✅  Task '{TASK_NAME}' triggered. The GUI should appear in -5 secondes."
        )
        print(f"   If nothing appears check: {PROJECT_DIR}\\startup_log.txt")
    else:
        print(f"❌  Failed to run task:\n{result.stderr}")


if __name__ == "__main__":
    actions = {"install": install, "remove": remove, "status": status, "run": run}
    if len(sys.argv) != 2 or sys.argv[1] not in actions:
        print("Usage: python -m usb_mirror_sync.autostart [install|remove|status|run]")
        sys.exit(1)
    actions[sys.argv[1]]()
