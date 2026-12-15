#!/usr/bin/env python3
import fcntl
import json
import os
import signal
import subprocess
import sys

STATE_DIR = os.path.expanduser("~/.local/state")
STATE_FILE = os.path.join(STATE_DIR, "caffeine_enabled")
RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR", f"/tmp/caffeine-{os.getuid()}")
PID_FILE = os.path.join(RUNTIME_DIR, "caffeine-inhibit.pid")
LOCK_FILE = os.path.join(RUNTIME_DIR, "caffeine-inhibit.lock")


def is_pid_running(pid):
    try:
        os.kill(pid, 0)
        cmdline_path = f"/proc/{pid}/cmdline"
        if os.path.exists(cmdline_path):
            with open(cmdline_path, "rb") as f:
                cmdline = f.read().decode(errors="ignore")
            return "systemd-inhibit" in cmdline
        return True
    except (OSError, ValueError):
        return False


def get_running_pid():
    if not os.path.exists(PID_FILE):
        return None
    try:
        with open(PID_FILE) as f:
            pid = int(f.read().strip())
        if is_pid_running(pid):
            return pid
    except Exception:
        pass
    return None


def start_inhibitor():
    if get_running_pid() is not None:
        return
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    proc = subprocess.Popen(
        [
            "systemd-inhibit",
            "--what=idle:sleep",
            "--who=Waybar Caffeine",
            "--why=Caffeine Mode Active",
            "--mode=block",
            "python3",
            "-c",
            "import signal; signal.pause()",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    with open(PID_FILE, "w") as f:
        f.write(str(proc.pid))


def stop_inhibitor():
    pid = get_running_pid()
    if pid is not None:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    if os.path.exists(PID_FILE):
        try:
            os.remove(PID_FILE)
        except OSError:
            pass


def sync_state():
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    with open(LOCK_FILE, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        enabled = os.path.exists(STATE_FILE)
        if enabled:
            start_inhibitor()
        else:
            stop_inhibitor()
        return enabled


def toggle():
    os.makedirs(STATE_DIR, exist_ok=True)
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    with open(LOCK_FILE, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
            stop_inhibitor()
        else:
            with open(STATE_FILE, "w") as f:
                f.write("1\n")
            start_inhibitor()
    subprocess.run(["pkill", "-RTMIN+8", "waybar"], check=False)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--toggle":
        toggle()
        return

    enabled = sync_state()
    if enabled:
        payload = {
            "text": "󰅶 ",
            "tooltip": "<span foreground='#98c379'>󰅶 Caffeine Mode Active</span>\nPrevents system from going to sleep (Persistent)",
            "class": "activated",
        }
    else:
        payload = {
            "text": "󰾪 ",
            "tooltip": "<span foreground='#e06c75'>󰾪 Caffeine Mode Inactive</span>\nSystem will follow normal power settings",
            "class": "deactivated",
        }

    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
