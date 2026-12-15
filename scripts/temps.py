#!/usr/bin/env python3
import glob
import json
import os


def read_temp(path):
    try:
        with open(path) as f:
            return round(int(f.read().strip()) / 1000)
    except Exception:
        return None


def get_temps():
    cpu = None
    dgpu = None
    dgpu_junc = None
    dgpu_mem = None
    igpu = None

    for p in sorted(glob.glob('/sys/class/hwmon/hwmon*')):
        name_f = os.path.join(p, 'name')
        if not os.path.exists(name_f):
            continue
        try:
            with open(name_f) as f:
                name = f.read().strip()
        except Exception:
            continue

        if name == 'k10temp':
            cpu = read_temp(os.path.join(p, 'temp1_input'))
        elif name == 'amdgpu':
            dev_path = os.path.realpath(os.path.join(p, 'device'))
            is_dgpu = dev_path.endswith('0000:03:00.0') or os.path.exists(
                os.path.join(p, 'temp2_input')
            )
            if is_dgpu:
                dgpu = read_temp(os.path.join(p, 'temp1_input'))
                dgpu_junc = read_temp(os.path.join(p, 'temp2_input'))
                dgpu_mem = read_temp(os.path.join(p, 'temp3_input'))
            else:
                igpu = read_temp(os.path.join(p, 'temp1_input'))

    return cpu, dgpu, dgpu_junc, dgpu_mem, igpu


def fmt(val):
    return str(val) if val is not None else "--"


def color_temp(val):
    if val is None:
        return "--"
    if val >= 90:
        return f"<span foreground='#FF5555'>{val}</span>"
    if val >= 85:
        return f"<span foreground='#FF6666'>{val}</span>"
    if val >= 80:
        return f"<span foreground='#FF7B72'>{val}</span>"
    return str(val)


def main():
    cpu, dgpu, dgpu_junc, dgpu_mem, igpu = get_temps()

    text = f" {color_temp(cpu)}/{color_temp(dgpu)}/{color_temp(igpu)}°C"
    cls = "normal"

    dgpu_extra = ""
    if dgpu_junc is not None or dgpu_mem is not None:
        parts = []
        if dgpu_junc is not None:
            parts.append(f"junction: {dgpu_junc}°C")
        if dgpu_mem is not None:
            parts.append(f"mem: {dgpu_mem}°C")
        dgpu_extra = f" ({', '.join(parts)})"

    tooltip = (
        "Temperatures (CPU / dGPU / iGPU):\n"
        f"• CPU (Ryzen 9 6900HS): {fmt(cpu)}°C\n"
        f"• dGPU (RX 6700S): {fmt(dgpu)}°C{dgpu_extra}\n"
        f"• iGPU (Radeon 680M): {fmt(igpu)}°C"
    )

    print(json.dumps({
        "text": text,
        "tooltip": tooltip,
        "class": cls
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
