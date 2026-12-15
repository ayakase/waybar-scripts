#!/usr/bin/env python3
import json
import subprocess
import sys
import gi
from gi.repository import Gio, GLib

PROFILES = {
    'saver': {
        'name': 'power-saver',
        'icon': '󰾅',
        'label': 'Power Saver',
        'notify_icon': 'power-profile-power-saver',
        'notify_msg': 'Power Saver Mode Activated'
    },
    'power-saver': {
        'name': 'power-saver',
        'icon': '󰾅',
        'label': 'Power Saver',
        'notify_icon': 'power-profile-power-saver',
        'notify_msg': 'Power Saver Mode Activated'
    },
    'balanced': {
        'name': 'balanced',
        'icon': '󰾆',
        'label': 'Balanced',
        'notify_icon': 'power-profile-balanced',
        'notify_msg': 'Balanced Mode Activated'
    },
    'performance': {
        'name': 'performance',
        'icon': '󰓅',
        'label': 'Performance',
        'notify_icon': 'power-profile-performance',
        'notify_msg': 'Performance Mode Activated'
    }
}

def get_active_profile():
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        res = bus.call_sync(
            'net.hadess.PowerProfiles',
            '/net/hadess/PowerProfiles',
            'org.freedesktop.DBus.Properties',
            'Get',
            GLib.Variant('(ss)', ('net.hadess.PowerProfiles', 'ActiveProfile')),
            GLib.VariantType('(v)'),
            Gio.DBusCallFlags.NONE,
            800,
            None
        )
        return str(res.unpack()[0])
    except Exception:
        return 'balanced'

def set_profile(target):
    cfg = PROFILES.get(target, PROFILES['balanced'])

    # 1. Switch power profile
    try:
        subprocess.run(['powerprofilesctl', 'set', cfg['name']], check=True)
    except Exception:
        pass

    # 2. Update waybar pill
    try:
        subprocess.run(['pkill', '-SIGRTMIN+9', 'waybar'], check=False)
    except Exception:
        pass

    # 3. Send notification
    try:
        subprocess.run([
            'notify-send',
            '-a', 'Power Profile',
            '-i', cfg['notify_icon'],
            '-r', '2594',
            'Power Profile',
            cfg['notify_msg'],
            '-t', '2500'
        ], check=False)
    except Exception:
        pass

def main():
    if len(sys.argv) > 2 and sys.argv[1] == 'set':
        set_profile(sys.argv[2])
        return

    target = sys.argv[1] if len(sys.argv) > 1 else 'balanced'
    cfg = PROFILES.get(target, PROFILES['balanced'])
    active = get_active_profile()

    is_active = (active == cfg['name'])
    cls = 'active' if is_active else 'inactive'
    status_text = f"{cfg['label']} (Active)" if is_active else f"Switch to {cfg['label']}"

    print(json.dumps({
        'text': cfg['icon'],
        'class': cls,
        'tooltip': status_text
    }, ensure_ascii=False))

if __name__ == '__main__':
    main()
