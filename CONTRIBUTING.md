# Contributing to OpenForge

We want drivers for every smart device on the planet. Here's how to add one.

## Adding a new device driver

### Step 1: Research the protocol

Before writing any code, figure out how the device communicates:

- **Wireshark** — capture UDP/TCP traffic between the vendor app and the device
- **Existing projects** — search GitHub for reverse-engineered protocols
- **mDNS/SSDP** — check what services the device advertises
- **Vendor documentation** — some manufacturers publish local APIs

### Step 2: Document the protocol

Create `docs/protocols/DEVICENAME_PROTOCOL.md` with:

- Transport (UDP, TCP, HTTP, BLE)
- Port number
- Encryption method (if any)
- Discovery flow (how to find devices on the network)
- Binding/authentication flow
- Command format with all parameters
- Status response format
- Error handling

See [docs/protocols/GREE_PROTOCOL.md](docs/protocols/GREE_PROTOCOL.md) as the
reference example. The documentation is as valuable as the code.

### Step 3: Write the driver

Create `openforge/drivers/devicename.py`:

```python
from openforge.protocols.base import Device, DeviceInfo, DeviceStatus

class MyDevice(Device):
    DRIVER_NAME = "mydevice"
    
    @classmethod
    def _discover_raw(cls, timeout=3.0):
        # Scan network, return list of DeviceInfo
        ...
    
    @classmethod
    def connect(cls, ip, port=None):
        # Connect directly by IP
        ...
    
    def bind(self):
        # Key exchange / authentication
        ...
    
    def set(self, **kwargs):
        # Send commands: power="on", temperature=22
        ...
    
    def status(self):
        # Read current state, return DeviceStatus
        ...
```

### Step 4: Add examples

Create `examples/devicename_basic.py` showing discovery, connection, and basic control.

### Step 5: Export from package

Add your device to `openforge/__init__.py`:

```python
from openforge.drivers.mydevice import MyDevice
```

### Step 6: Submit a PR

Include:
- [ ] Protocol documentation in `docs/protocols/`
- [ ] Driver implementation in `openforge/drivers/`
- [ ] At least one example in `examples/`
- [ ] Updated `__init__.py` with the new import

## Naming conventions

| Thing | Convention | Example |
|-------|-----------|---------|
| Driver class | PascalCase, brand name | `Gree`, `Tuya`, `Kasa` |
| File name | lowercase brand | `gree.py`, `tuya.py` |
| Parameters | snake_case, human-readable | `power`, `fan_speed`, `temperature` |
| Protocol doc | UPPERCASE_PROTOCOL.md | `GREE_PROTOCOL.md` |

## Parameter naming rules

Use consistent names across all drivers so users don't have to memorize
vendor-specific terminology:

| Use this | Not this |
|----------|----------|
| `power` | `on_off`, `state`, `Pow` |
| `temperature` | `temp`, `SetTem`, `target_temp` |
| `fan_speed` | `WdSpd`, `fan`, `speed` |
| `mode` | `Mod`, `op_mode` |
| `brightness` | `bright`, `dimmer`, `level` |

## Code style

- Python 3.9+ type hints
- Docstrings on all public methods
- f-strings for formatting
- `snake_case` for functions and variables
- `PascalCase` for classes
- No print statements in library code (use logging)

## Testing

Test against real hardware when possible. If you don't have the device,
mock the UDP/TCP layer and test the protocol encoding/decoding.

```bash
python -m pytest tests/
```

## Questions?

Open an issue on GitHub. We're friendly.
