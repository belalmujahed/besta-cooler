# Firmware (ESPHome)

One firmware image for every board: `besta-cooler.yaml`. Each board names itself
`besta-cooler-<last 3 bytes of MAC>`, and Home Assistant discovers each one separately.
Rename it in Home Assistant (e.g. "Bay 1 Xbox"), then set its per-bay settings there.

## Setup (once)
- Python **3.13** (ESP-IDF's Python packages don't support 3.15 yet). In PowerShell, not Git Bash, since ESP-IDF refuses MSYS:
  ```
  py install 3.13
  py -V:3.13 -m venv .venv
  .\.venv\Scripts\python -m pip install esphome
  ```
- Copy `secrets.yaml.example` to `secrets.yaml` (git-ignored) and fill in Wi-Fi. `api_key` is shared by all boards.

## Flash
- First time, over USB-C (no 12 V needed; the fans won't spin on USB power alone):
  `.\.venv\Scripts\esphome run besta-cooler.yaml --device COM3`.
  If the port doesn't show up, hold BOOT, tap RESET, release BOOT.
- After that, over Wi-Fi: `.\.venv\Scripts\esphome run besta-cooler.yaml --device besta-cooler-a1b2c3.local`.
- Home Assistant: Settings → Devices & services → ESPHome shows the new board; enter `api_key` when asked.

## Per-bay settings (device page → Configuration)
| Setting | Bay 1 Xbox | Bay 2 AVR | Bay 3 PS5 |
|---|---|---|---|
| Console sense fitted | on | off | on |
| Fan 2 fitted | on | off | on |
| Intake / Exhaust / Ambient probe | pick Probe 1–3 | | |

**Assigning probes:** "Probes found" (diagnostics) lists the DS18B20s on the bus as Probe 1, 2, 3.
Warm one probe in your hand and watch which "Probe N" rises, then choose it in the matching select.
Probe numbers follow ROM-address order, so adding or swapping a probe can renumber them; check the selects afterwards.

## Behaviour
- **Auto:** duty = max(ramp over ΔT exhaust−intake from 3 °C → 12 °C, ramp over exhaust 40 °C → 50 °C),
  never below `min_duty` (25 %) while running. Fans power off (true 0 RPM) when the console is off
  (or console sense isn't fitted) and the bay is cool: ΔT < 2 °C and exhaust < 32 °C. They come back at ΔT ≥ 3 °C or exhaust ≥ 34 °C.
- **Faults:** a missing intake/exhaust reading, or a role with no probe assigned → 100 %. A fresh board in Auto therefore runs flat out until probes are assigned. The hardware also boots at 100 % before the firmware runs.
- **Manual:** the "Fans" entity sets on/off and speed (off = powered down); exhaust ≥ 50 °C still forces 100 %. The board remembers the mode.
- **Door:** opening fades the compartment light on (300 ms), closing fades it off (1 s), and it switches off after 5 min with the door open.
  Turn off "Door controls light" to drive the light from Home Assistant only.
- **Backlight** (J10) is on every board; it only does something where Q7 is fitted.
- Runs fully without Wi-Fi or Home Assistant (no reboot timeouts).

The curve thresholds are substitutions at the top of `besta-cooler.yaml`.
