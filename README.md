# OpenForge

**Control smart devices on your local network. No cloud, no accounts, just code.**

```python
from openforge import Gree

ac = Gree.connect("192.168.1.50")
ac.cool(22)
print(ac.room_temperature())  # 25°C
```

OpenForge is an open source Python library for communicating with IoT devices
using their native local protocols. No vendor clouds, no API keys, no internet
required. Your commands go directly from your code to the device over your
local network.

## Supported devices

| Device | Status | Protocol |
|--------|--------|----------|
| **Gree / Tosot / Cooper&Hunter HVAC** | ✅ Full support | UDP/AES-128-ECB |
| Tuya / Smart Life | 🔜 Coming soon | UDP/TCP/AES |
| TP-Link Kasa | 🔜 Coming soon | TCP/XOR |
| Shelly | 🔜 Coming soon | HTTP REST |
| Midea / Haier HVAC | 🔜 Planned | TCP/AES |
| Xiaomi BLE sensors | 🔜 Planned | BLE GATT |

## Install

```bash
pip install openforge
```

## Quick start

### Discover devices on your network

```python
from openforge import Gree

# Find all Gree AC units
units = Gree.discover()
for ac in units:
    print(f"{ac.name} at {ac.ip}")
```

### Control a device

```python
ac = units[0]

# Turn on, cool mode, 22°C
ac.set(power="on", mode="cool", temperature=22, fan_speed="medium")

# Or use convenience methods
ac.cool(22)
ac.heat(25, "low")
ac.off()
```

### Read device status

```python
status = ac.status()
print(f"Power: {status.power}")                   # "on"
print(f"Mode: {status.mode}")                      # "cool"
print(f"Set temp: {status.temperature}°C")         # 22
print(f"Room temp: {status.temperature_current}°C") # 25
print(f"Fan: {status.fan_speed}")                  # "medium"
```

### Connect directly by IP

```python
ac = Gree.connect("192.168.1.50")
ac.cool(22)
```

### Control multiple devices

```python
units = Gree.discover()

# Set all units to the same temperature
for ac in units:
    ac.cool(22)
    print(f"Set {ac.name} to cool 22°C")
```

## How it works

OpenForge reverse-engineers the local network protocols used by smart devices.
When you call `ac.set(temperature=22)`, here's what happens:

1. Your command is translated to the device's native protocol
2. Encrypted with AES-128-ECB (for Gree devices)
3. Sent as a UDP packet directly to the device on your network
4. The device responds with confirmation
5. No cloud server is involved at any point

See [docs/protocols/](docs/protocols/) for complete protocol documentation.

## Gree HVAC — full parameter reference

### Settable parameters

| Parameter | Values |
|-----------|--------|
| `power` | `"on"`, `"off"` |
| `mode` | `"auto"`, `"cool"`, `"dry"`, `"fan"`, `"heat"` |
| `temperature` | `16`-`30` (Celsius) |
| `fan_speed` | `"auto"`, `"low"`, `"med_low"`, `"medium"`, `"med_high"`, `"high"` |
| `swing_vertical` | `"off"`, `"full"`, `"up"`, `"mid_up"`, `"middle"`, `"mid_down"`, `"down"` |
| `swing_horizontal` | `"off"`, `"full"`, `"left"`, `"mid_left"`, `"middle"`, `"mid_right"`, `"right"` |
| `turbo` | `"on"`, `"off"` |
| `quiet` | `"on"`, `"off"` |
| `light` | `"on"`, `"off"` |
| `sleep` | `"on"`, `"off"` |
| `energy_save` | `"on"`, `"off"` |

### Status fields

| Field | Type | Description |
|-------|------|-------------|
| `temperature_current` | int | Room temperature in °C |
| `temperature` | int | Set temperature in °C |
| `power` | str | "on" / "off" |
| `mode` | str | Current mode |
| `fan_speed` | str | Current fan speed |

## Project structure

```
openforge/
├── openforge/
│   ├── __init__.py              # Package entry: from openforge import Gree
│   ├── drivers/
│   │   ├── gree.py              # Gree HVAC driver (full)
│   │   ├── tuya.py              # Tuya driver (coming soon)
│   │   └── kasa.py              # Kasa driver (coming soon)
│   ├── protocols/
│   │   └── base.py              # Base Device class all drivers extend
│   └── utils/
│       ├── crypto.py            # AES encryption utilities
│       └── network.py           # UDP broadcast/send utilities
├── docs/
│   └── protocols/
│       └── GREE_PROTOCOL.md     # Complete Gree protocol reference
├── examples/
│   ├── gree_basic.py            # Basic discovery and control
│   ├── gree_multi.py            # Multi-unit control
│   └── gree_monitor.py          # Temperature monitoring
├── tests/
├── pyproject.toml
├── LICENSE                      # MIT
└── CONTRIBUTING.md
```

## Contributing

We want drivers for every smart device. See [CONTRIBUTING.md](CONTRIBUTING.md)
for how to add a new driver.

The short version:
1. Pick a device you own
2. Document the protocol in `docs/protocols/`
3. Write a driver in `openforge/drivers/`
4. Add examples in `examples/`
5. Submit a PR

## Related projects

OpenForge is the open source device library from the [NodeForge](https://nodeforge.io)
platform. NodeForge adds cloud orchestration, visual programming, and mesh
networking on top of OpenForge's device drivers. OpenForge works standalone —
no NodeForge hardware required.

## License

MIT — do whatever you want with it.
