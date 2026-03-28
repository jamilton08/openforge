"""
OpenForge — Base Driver Interface

Every device driver inherits from this class.
Implement discover(), bind(), set(), status(), and you have a new driver.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DeviceInfo:
    """Information about a discovered device."""
    id: str = ""
    name: str = ""
    ip: str = ""
    port: int = 0
    mac: str = ""
    brand: str = ""
    model: str = ""
    firmware: str = ""
    driver: str = ""


@dataclass
class DeviceStatus:
    """Current state of a device. Fields vary by device type."""
    raw: dict = field(default_factory=dict)

    def __getattr__(self, name):
        if name in self.__dict__.get("raw", {}):
            return self.raw[name]
        raise AttributeError(f"No status field '{name}'")

    def __repr__(self):
        items = ", ".join(f"{k}={v!r}" for k, v in self.raw.items())
        return f"DeviceStatus({items})"

    def to_dict(self):
        return dict(self.raw)


class BaseDriver(ABC):
    """
    Base class for all OpenForge device drivers.

    Every driver must implement:
        discover()  — find devices on the network
        bind()      — pair/authenticate with a device
        set()       — send commands to a device
        status()    — read current state from a device

    Optional:
        close()     — release resources
    """

    def __init__(self, device_info: DeviceInfo):
        self.info = device_info
        self._bound = False
        self._device_key = None

    @classmethod
    @abstractmethod
    def discover(cls, timeout: float = 3.0) -> list:
        """
        Scan the local network for devices this driver handles.

        Returns:
            List of driver instances, one per discovered device.
        """
        pass

    @classmethod
    def connect(cls, ip: str, port: int = None) -> "BaseDriver":
        """
        Connect directly to a device by IP address.
        Discovers the specific device, binds, and returns a ready instance.
        """
        devices = cls.discover(timeout=3.0)
        for dev in devices:
            if dev.info.ip == ip:
                dev.bind()
                return dev
        raise ConnectionError(f"No device found at {ip}")

    @abstractmethod
    def bind(self) -> bool:
        """
        Pair/authenticate with the device.
        Must be called before set() or status().

        Returns:
            True on success, False on failure.
        """
        pass

    @abstractmethod
    def set(self, **kwargs) -> bool:
        """
        Send commands to the device.

        Args:
            **kwargs: Parameter names and values.
                      e.g., power="on", temperature=72, mode="cool"

        Returns:
            True on success, False on failure.
        """
        pass

    @abstractmethod
    def status(self) -> DeviceStatus:
        """
        Read current state from the device.

        Returns:
            DeviceStatus with all current parameters.
        """
        pass

    def close(self):
        """Release resources. Override if needed."""
        pass

    @property
    def is_bound(self) -> bool:
        return self._bound

    def __repr__(self):
        return f"{self.__class__.__name__}(name={self.info.name!r}, ip={self.info.ip!r})"

    def __enter__(self):
        if not self._bound:
            self.bind()
        return self

    def __exit__(self, *args):
        self.close()
