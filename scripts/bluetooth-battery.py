#!/usr/bin/env python3
import json
import re
import signal
import subprocess
import sys
import gi

from gi.repository import Gio, GLib

def get_icon(dev_type):
    if dev_type == 'mouse':
        return '󰍽'
    elif dev_type == 'keyboard':
        return '󰌌'
    elif dev_type == 'audio':
        return '󰋋'
    elif dev_type == 'gamepad':
        return '󰊴'
    return ''

class BluetoothBatteryMonitor:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.debounce_source = None
        self.last_output = None

    def query_bluetooth_devices(self):
        devices = []
        seen = set()

        # Check adapter power state
        adapter_powered = False

        # 1. Query BlueZ directly for connected Bluetooth devices
        try:
            res = self.bus.call_sync(
                'org.bluez',
                '/',
                'org.freedesktop.DBus.ObjectManager',
                'GetManagedObjects',
                None,
                GLib.VariantType('(a{oa{sa{sv}}})'),
                Gio.DBusCallFlags.NONE,
                2000,
                None
            )
            objs = res.unpack()[0]
            for path, interfaces in objs.items():
                if 'org.bluez.Adapter1' in interfaces:
                    if interfaces['org.bluez.Adapter1'].get('Powered'):
                        adapter_powered = True

                if 'org.bluez.Device1' in interfaces:
                    dev_props = interfaces['org.bluez.Device1']
                    if dev_props.get('Connected'):
                        mac = dev_props.get('Address', '').upper()
                        if mac in seen:
                            continue
                        name = dev_props.get('Alias') or dev_props.get('Name') or 'Bluetooth Device'
                        icon = dev_props.get('Icon', '').lower()
                        battery = None
                        if 'org.bluez.Battery1' in interfaces:
                            battery = interfaces['org.bluez.Battery1'].get('Percentage')

                        dev_type = 'peripheral'
                        if 'mouse' in icon:
                            dev_type = 'mouse'
                        elif 'keyboard' in icon:
                            dev_type = 'keyboard'
                        elif any(k in icon for k in ['headset', 'headphones', 'audio', 'earset']):
                            dev_type = 'audio'
                        elif any(k in icon for k in ['gamepad', 'gaming', 'joystick']):
                            dev_type = 'gamepad'

                        seen.add(mac)
                        devices.append({
                            'name': name,
                            'battery': battery,
                            'type': dev_type,
                            'id': mac
                        })
        except Exception:
            pass

        # 2. Query UPower for battery percentages of any BlueZ devices missing Battery1
        try:
            res = self.bus.call_sync(
                'org.freedesktop.UPower',
                '/org/freedesktop/UPower',
                'org.freedesktop.UPower',
                'EnumerateDevices',
                None,
                GLib.VariantType('(ao)'),
                Gio.DBusCallFlags.NONE,
                2000,
                None
            )
            dev_paths = res.unpack()[0]
            for path in dev_paths:
                if 'dev_' not in path:
                    continue
                try:
                    props = self.bus.call_sync(
                        'org.freedesktop.UPower',
                        path,
                        'org.freedesktop.DBus.Properties',
                        'GetAll',
                        GLib.Variant('(s)', ('org.freedesktop.UPower.Device',)),
                        GLib.VariantType('(a{sv})'),
                        Gio.DBusCallFlags.NONE,
                        2000,
                        None
                    ).unpack()[0]
                except Exception:
                    continue

                native = props.get('NativePath', '')
                if 'bluez' not in native.lower():
                    continue

                mac_part = path.split('dev_')[-1].replace('_', ':').upper()
                pct = props.get('Percentage')
                if pct is not None:
                    # Update existing device battery
                    for d in devices:
                        if d['id'] == mac_part and d['battery'] is None:
                            d['battery'] = int(round(pct))
        except Exception:
            pass

        return adapter_powered, devices

    def generate_json(self):
        powered, devices = self.query_bluetooth_devices()

        if not powered and not devices:
            return json.dumps({
                'text': '󰂲',
                'tooltip': 'Bluetooth is powered off\nClick to open Bluetooth Manager',
                'class': 'disabled'
            }, ensure_ascii=False)

        if not devices:
            return json.dumps({
                'text': '',
                'tooltip': 'Bluetooth: No devices connected\nClick to open Bluetooth Manager',
                'class': 'disconnected'
            }, ensure_ascii=False)

        text_parts = []
        tooltip_lines = ['Connected Bluetooth Devices:']
        min_bat = 100

        for d in devices:
            icon = get_icon(d['type'])
            d_type = d['type'].capitalize()
            if d['battery'] is not None:
                text_parts.append(f"{icon} {d['battery']}%")
                tooltip_lines.append(f"• {d['name']}: {d['battery']}% ({d_type})")
                min_bat = min(min_bat, d['battery'])
            else:
                text_parts.append(f"{icon} {d['name']}")
                tooltip_lines.append(f"• {d['name']}: Connected ({d_type})")

        tooltip_lines.append('\nClick to open Bluetooth Manager')

        cls = 'connected'
        if min_bat <= 15:
            cls += ' critical'
        elif min_bat <= 25:
            cls += ' warning'

        return json.dumps({
            'text': '  '.join(text_parts),
            'tooltip': '\n'.join(tooltip_lines),
            'class': cls,
            'percentage': min_bat if min_bat <= 100 else None
        }, ensure_ascii=False)

    def force_refresh(self):
        self.last_output = None
        self.emit_update()
        powered, devices = self.query_bluetooth_devices()
        if not powered and not devices:
            body = "Bluetooth is powered off"
        elif not devices:
            body = "No devices connected"
        else:
            lines = []
            for d in devices:
                if d['battery'] is not None:
                    lines.append(f"• {d['name']}: {d['battery']}%")
                else:
                    lines.append(f"• {d['name']}: Connected")
            body = "\n".join(lines)

        try:
            subprocess.run([
                'notify-send',
                '-a', 'Bluetooth',
                '-i', 'bluetooth',
                '-r', '2593',
                'Bluetooth Battery Refreshed',
                body,
                '-t', '3000'
            ], check=False)
        except Exception:
            pass
        return False

    def emit_update(self):
        self.debounce_source = None
        data = self.generate_json()
        if data != self.last_output:
            self.last_output = data
            sys.stdout.write(data + '\n')
            sys.stdout.flush()
        return False  # GLib timeout one-shot

    def trigger_debounced_update(self):
        if self.debounce_source is not None:
            GLib.source_remove(self.debounce_source)
        # Debounce 300ms to let connections settle and properties populate
        self.debounce_source = GLib.timeout_add(300, self.emit_update)

    def on_dbus_signal(self, connection, sender, path, iface, signal, params, user_data):
        self.trigger_debounced_update()

    def run(self):
        # Initial emission
        self.emit_update()

        # Handle SIGUSR1 for manual reload/refresh button
        signal.signal(signal.SIGUSR1, lambda signum, frame: GLib.idle_add(self.force_refresh))

        # Subscribe to D-Bus signals for BlueZ and UPower
        self.bus.signal_subscribe(
            'org.bluez', None, None, None, None,
            Gio.DBusSignalFlags.NONE, self.on_dbus_signal, None
        )
        self.bus.signal_subscribe(
            'org.freedesktop.UPower', None, None, None, None,
            Gio.DBusSignalFlags.NONE, self.on_dbus_signal, None
        )

        # Periodic refresh every 5 minutes (300 seconds)
        GLib.timeout_add_seconds(300, self.on_timer)

        loop = GLib.MainLoop()
        try:
            loop.run()
        except (KeyboardInterrupt, SystemExit):
            pass

    def on_timer(self):
        self.emit_update()
        return True  # repeat every 300 seconds

if __name__ == '__main__':
    monitor = BluetoothBatteryMonitor()
    monitor.run()
