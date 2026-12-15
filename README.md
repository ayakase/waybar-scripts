# waybar-scripts

A small collection of custom [Waybar](https://github.com/Alexays/Waybar) modules
written in Python, extracted from a personal [HyDE](https://hydeproject.pages.dev/)
setup on Hyprland (Arch/CachyOS).

Each script prints JSON for a Waybar `custom/` module (`return-type: json`), so
they are independent of any particular layout or theme.

## Scripts

| Script | Waybar module | Shows | Depends on |
|---|---|---|---|
| `temps.py` | `custom/temps` | CPU / dGPU / iGPU temperatures from `hwmon` | AMD `k10temp` + `amdgpu` drivers |
| `fanrpm.py` | `custom/fanrpm` | CPU/GPU fan RPM from `hwmon` | ASUS `asus` hwmon driver |
| `caffeine.py` | `custom/caffeine` | Idle/sleep inhibitor toggle | `systemd-inhibit`, `pkill` |
| `mediastatus.py` | `custom/media` | Now playing (title/artist/status) | PyGObject, `playerctl` |
| `powerprofile.py` | `custom/pp-*` | Active power profile + click to switch | PyGObject, `power-profiles-daemon`, `notify-send` |
| `bluetooth-battery.py` | `custom/bluetooth-battery` | Connected Bluetooth devices and battery levels | PyGObject, BlueZ, UPower, `notify-send`, `blueman-manager` (optional) |
| `openrouter.py` | `custom/openrouter` | OpenRouter month-to-date spend and remaining credits | Python standard library only + management key |

Notes:

- `temps.py` maps `k10temp` to the CPU and `amdgpu` to dGPU/iGPU. The tooltip
  labels ("Ryzen 9 6900HS", "RX 6700S", "Radeon 680M") are hardcoded — edit
  `get_temps()`/`main()` for a different machine.
- `fanrpm.py` expects the `asus` hwmon node with `fan1_input` (CPU) and
  `fan2_input` (GPU). On other hardware it will report `Off`.
- `caffeine.py` keeps its state in `~/.local/state/caffeine_enabled`, spawns a
  detached `systemd-inhibit`, and pokes Waybar with `pkill -RTMIN+8` after a
  toggle. `--toggle` is the click handler.
- `mediastatus.py` and `powerprofile.py` use `PyGObject` introspection; the
  BlueZ/UPower/Playerctl typelibs must be installed system-wide.
- Tooltips in `temps.py` and `caffeine.py` use Pango markup (`<span ...>`),
  which Waybar renders.

## Install

```bash
git clone https://github.com/ayakase/waybar-scripts.git
cd waybar-scripts

mkdir -p ~/.config/waybar/scripts
install -m755 scripts/*.py ~/.config/waybar/scripts/
```

Packages (Arch naming):

```bash
sudo pacman -S python-gobject playerctl power-profiles-daemon \
               bluez bluez-utils upower libnotify
```

## Wire into Waybar

`snippets/modules.jsonc` contains ready-made module and group definitions.
Two options:

1. Copy it to the modules directory that HyDE includes automatically:

```bash
mkdir -p ~/.config/waybar/modules
cp snippets/modules.jsonc ~/.config/waybar/modules/custom-scripts.jsonc
sed -i "s|/home/YOUR_USER|$HOME|g" ~/.config/waybar/modules/custom-scripts.jsonc
```

Then reference the modules/groups from your layout
(`~/.config/waybar/layouts/<name>.jsonc`), e.g.:

```jsonc
"modules-left":  ["group/pill#powerprofile", "custom/temps", "custom/fanrpm", "custom/caffeine"],
"modules-right": ["group/pill#openrouter", "group/pill#bluetooth", ...]
```

2. Or copy only the blocks you need into the layout and fix the absolute paths
   by hand. Waybar `exec` does not expand `~`, so use a full path.

Minimal layout entries:

```jsonc
"custom/temps": {
    "exec": "/home/you/.config/waybar/scripts/temps.py",
    "return-type": "json",
    "interval": 2,
    "tooltip": true
}
```

Each script can also be run directly to inspect its JSON output:

```bash
~/.config/waybar/scripts/temps.py
~/.config/waybar/scripts/openrouter.py
```

## OpenRouter module

The key is read from the `OPENROUTER_MANAGEMENT_KEY` environment variable; it is
never stored in this repo. Use a **management** key (OpenRouter
Settings → Keys), not a regular inference key.

With uwsm (HyDE default), put it in a file loaded at login:

```sh
# ~/.config/uwsm/env.d/90-openrouter.sh
export OPENROUTER_MANAGEMENT_KEY="sk-or-v1-..."
```

Apply immediately without re-login:

```bash
systemctl --user set-environment OPENROUTER_MANAGEMENT_KEY='sk-or-v1-...'
systemctl --user restart hyde-Hyprland-bar.service
```

How it works:

- `GET /credits` → total purchased credits and lifetime usage (real-time).
- `POST /analytics/query` → month-to-date and rolling 30-day spend, including
  today. This is the same API the OpenRouter Activity dashboard uses, so
  numbers match the website.
- `GET /activity` → fallback when the analytics query fails; it only covers
  completed UTC days, so the current day is missing.
- Pill text: `󰚩 $<month> | $<remaining> left`.
- Tooltip: month, last 30 days with request count, lifetime spend,
  remaining percentage, 7-day average and estimated days left.

These three endpoints are read-only management APIs and are **not billed**;
only model inference consumes credits. A run makes 3 requests, and the module
runs every 180 seconds (~1 request/minute).

If the key is missing or invalid, the module prints `󰚩 N/A` with the reason in
the tooltip instead of failing.

## Secrets

No credentials are committed here. `.gitignore` excludes Python caches, virtual
environments, `.env*`, `*.key`, `*.pem`, and similar files. Keep the OpenRouter
key in the environment (or a file outside this repo) only.

## License

No license file is included. Add one (e.g. MIT) if you intend to redistribute
these scripts.
