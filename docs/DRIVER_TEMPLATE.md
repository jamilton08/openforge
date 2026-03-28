# Driver Template

Use this as a starting point for writing a new OpenForge driver.

## File: `openforge/drivers/mydevice.py`

```python
"""
OpenForge Driver — MyDevice

Protocol: [UDP/TCP/HTTP/BLE]
Port: [default port]
Encryption: [none/AES/XOR/custom]
Discovery: [broadcast/mDNS/SSDP/BLE scan]

Usage:
    from openforge import MyDevice

    devices = MyDevice.discover()
    dev = devices[0]
    dev.set(power="on")
    print(dev.status())
"""

from typing import List, Optional
from openforge.protocols.base import Device, DeviceInfo, DeviceStatus
from openforge.utils.network import udp_broadcast, udp_send


class MyDevice(Device):
    DRIVER_NAME = "mydevice"
    DEFAULT_PORT = 12345

    @classmethod
    def _discover_raw(cls, timeout: float = 3.0) -> List[DeviceInfo]:
        """Scan the network for devices."""
        # 1. Send broadcast/scan packet
        # 2. Parse responses
        # 3. Return list of DeviceInfo
        responses = udp_broadcast({"t": "scan"}, cls.DEFAULT_PORT, timeout=timeout)
        devices = []
        for resp, ip in responses:
            devices.append(DeviceInfo(
                id=resp.get("id", ""),
                name=resp.get("name", "Unknown"),
                ip=ip,
                port=cls.DEFAULT_PORT,
                driver=cls.DRIVER_NAME,
            ))
        return devices

    @classmethod
    def connect(cls, ip: str, port: int = None) -> "MyDevice":
        """Connect directly by IP."""
        port = port or cls.DEFAULT_PORT
        # Discover at specific IP, bind, return instance
        ...

    def bind(self) -> None:
        """Authenticate with the device (if needed)."""
        # Some devices don't need binding (e.g., Shelly HTTP)
        self._bound = True

    def set(self, **kwargs) -> None:
        """Send commands to the device."""
        self._ensure_bound()
        # Translate kwargs to native protocol
        # Send to device
        # Check response

    def status(self) -> DeviceStatus:
        """Read current device state."""
        self._ensure_bound()
        # Request status from device
        # Parse response
        # Return DeviceStatus with human-readable keys
        return DeviceStatus(_data={"power": "on"})

    def _ensure_bound(self):
        if not self._bound:
            self.bind()
```

## Checklist

- [ ] `_discover_raw()` — scan network, return DeviceInfo list
- [ ] `connect()` — direct IP connection
- [ ] `bind()` — authentication / key exchange
- [ ] `set(**kwargs)` — send commands with human-readable parameter names
- [ ] `status()` — read state, return DeviceStatus
- [ ] Protocol doc in `docs/protocols/MYDEVICE_PROTOCOL.md`
- [ ] Example in `examples/mydevice_basic.py`
- [ ] Added to `openforge/__init__.py`
