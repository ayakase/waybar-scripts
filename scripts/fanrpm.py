#!/usr/bin/env python3
import glob
import json
import os

def get_fan_speeds():
    cpu_rpm = 0
    gpu_rpm = 0
    for p in glob.glob('/sys/class/hwmon/hwmon*'):
        name_f = os.path.join(p, 'name')
        if os.path.exists(name_f):
            try:
                with open(name_f) as f:
                    if f.read().strip() == 'asus':
                        f1 = os.path.join(p, 'fan1_input')
                        f2 = os.path.join(p, 'fan2_input')
                        if os.path.exists(f1):
                            with open(f1) as ff:
                                cpu_rpm = int(ff.read().strip())
                        if os.path.exists(f2):
                            with open(f2) as ff:
                                gpu_rpm = int(ff.read().strip())
                        break
            except Exception:
                pass
    return cpu_rpm, gpu_rpm

def main():
    cpu_rpm, gpu_rpm = get_fan_speeds()

    if cpu_rpm == 0 and gpu_rpm == 0:
        text = "󰈐 Off"
        cls = "silent"
    else:
        text = f"󰈐 {cpu_rpm}/{gpu_rpm} RPM"
        cls = "active"

    tooltip = f"Cooling Fans:\n• CPU Fan: {cpu_rpm} RPM\n• GPU Fan: {gpu_rpm} RPM"

    print(json.dumps({
        "text": text,
        "tooltip": tooltip,
        "class": cls
    }, ensure_ascii=False))

if __name__ == '__main__':
    main()
