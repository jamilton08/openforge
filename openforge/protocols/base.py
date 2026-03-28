"""
Base device class that all drivers extend.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class DeviceInfo:
    """Information about a discovered device."""
    id: str                     # Unique device identifier (usually MAC)
    name: str                   # Human-readable name
    ip: str                     # IP address on local network
    port: int                   # Communication port
    brand: str = ""             # Brand name
    model: str = ""             # Model string
    firmware: str = ""          # Firmware version
    mac: str = ""               # MAC address
    driver: str = ""            # Which driver handles this


@dataclass
class DeviceStatus:
    """Status response from a device.
    
    Access fields as attributes:
        status = ac.status()
        print(status.power)           # "on"
        print(status.temperature)     # 22
        print(status["fan_speed"])    # also works
    """
    _data: Dict[str, Any] = field(default_factory=dict, repr=False)
    
    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            return super().__getattribute__(name)
        data = super().__getattribute__("_data")
        if name in data:
            return data[name]
        raise AttributeError(f"No status field '{name}'")
    
    def __getitem__(self, key: str) -> Any:
        return self._data[key]
    
    def __contains__(self, key: str) -> bool:
        return key in self._data
    
    def __repr__(self) -> str:
        items = ", ".join(f"{k}={v!r}" for k, v in self._data.items())
        return f"DeviceStatus({items})"
    
    def to_dict(self) -> Dict[str, Any]:
        return dict(self._data)


class Device:
    """Base class for all OpenForge device drivers.
    
    Subclasses must implement:
        - _discover_raw() -> list of DeviceInfo
        - _bind(device_info) -> device key or session
        - _send_command(params) -> response
        - _read_status() -> dict of raw status
    """
    
    DRIVER_NAME = "base"
    
    def __init__(self, info: DeviceInfo):
        self.info = info
        self._bound = False
        self._key = None
    
    @classmethod
    def discover(cls, timeout: float = 3.0) -> list:
        """Discover all devices of this type on the local network.
        
        Returns:
            List of connected Device instances
        """
        raw = cls._discover_raw(timeout=timeout)
        devices = []
        for info in raw:
            dev = cls(info)
            try:
                dev.bind()
                devices.append(dev)
            except Exception:
                # Device found but bind failed — skip
                devices.append(dev)
        return devices
    
    @classmethod
    def connect(cls, ip: str, port: Optional[int] = None) -> "Device":
        """Connect directly to a device by IP address.
        
        Args:
            ip: Device IP address
            port: Override default port
        """
        raise NotImplementedError
    
    def bind(self) -> None:
        """Establish a session with the device (key exchange, auth, etc.)"""
        raise NotImplementedError
    
    def set(self, **kwargs) -> None:
        """Set device parameters.
        
        Args:
            **kwargs: Parameter name=value pairs
                      e.g., power="on", temperature=22, mode="cool"
        """
        raise NotImplementedError
    
    def status(self) -> DeviceStatus:
        """Read the current device status.
        
        Returns:
            DeviceStatus with all readable parameters
        """
        raise NotImplementedError
    
    @classmethod
    def _discover_raw(cls, timeout: float = 3.0) -> list:
        """Subclass implements: scan the network for devices."""
        raise NotImplementedError
    
    @property
    def name(self) -> str:
        return self.info.name
    
    @property
    def ip(self) -> str:
        return self.info.ip
    
    @property
    def id(self) -> str:
        return self.info.id
    
    @property
    def is_bound(self) -> bool:
        return self._bound
    
    def __repr__(self) -> str:
        bound = "bound" if self._bound else "unbound"
        return f"{self.__class__.__name__}(name={self.info.name!r}, ip={self.info.ip!r}, {bound})"
