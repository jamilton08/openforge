"""
OpenForge Driver — Gree Smart HVAC

Controls Gree, Tosot, Cooper & Hunter, Innova, and other brands
using the Gree WiFi protocol over UDP port 7000.

Usage:
    from openforge import Gree

    # Find all units
    units = Gree.discover()
    
    # Control
    ac = units[0]
    ac.set(power="on", mode="cool", temperature=72)
    
    # Read
    status = ac.status()
    print(f"Room temp: {status.temperature_current}°C")
    
    # Direct connect
    ac = Gree.connect("192.168.1.50")
    ac.set(power="off")
"""

from typing import List, Optional, Dict, Any
from openforge.protocols.base import Device, DeviceInfo, DeviceStatus
from openforge.utils.crypto import encrypt, decrypt
from openforge.utils.network import udp_broadcast, udp_send

DEFAULT_KEY = "a3K8Bx%2r8Y7#xDh"
GREE_PORT = 7000


# ── Value mappings: human-readable ↔ protocol values ──────────

MODE_MAP = {"auto": 0, "cool": 1, "dry": 2, "fan": 3, "heat": 4}
MODE_REVERSE = {v: k for k, v in MODE_MAP.items()}

FAN_MAP = {"auto": 0, "low": 1, "med_low": 2, "medium": 3, "med_high": 4, "high": 5}
FAN_REVERSE = {v: k for k, v in FAN_MAP.items()}

SWING_V_MAP = {"off": 0, "full": 1, "up": 2, "mid_up": 3, "middle": 4, "mid_down": 5, "down": 6}
SWING_V_REVERSE = {v: k for k, v in SWING_V_MAP.items()}

SWING_H_MAP = {"off": 0, "full": 1, "left": 2, "mid_left": 3, "middle": 4, "mid_right": 5, "right": 6}
SWING_H_REVERSE = {v: k for k, v in SWING_H_MAP.items()}

ON_OFF = {"on": 1, "off": 0}
ON_OFF_REVERSE = {1: "on", 0: "off"}

# Maps our human-readable param names → Gree protocol keys + value converters
PARAM_MAP = {
    "power":            ("Pow",         ON_OFF),
    "mode":             ("Mod",         MODE_MAP),
    "temperature":      ("SetTem",      None),      # int, pass through
    "temperature_unit": ("TemUn",       {"C": 0, "F": 1}),
    "fan_speed":        ("WdSpd",       FAN_MAP),
    "swing_vertical":   ("SwUpDn",      SWING_V_MAP),
    "swing_horizontal": ("SwingLfRig",  SWING_H_MAP),
    "turbo":            ("Tur",         ON_OFF),
    "quiet":            ("Quiet",       ON_OFF),
    "light":            ("Lig",         ON_OFF),
    "health":           ("Health",      ON_OFF),
    "blow":             ("Blo",         ON_OFF),
    "sleep":            ("SwhSlp",      ON_OFF),
    "energy_save":      ("SvSt",        ON_OFF),
    "freeze_protect":   ("StHt",        ON_OFF),
}

# Reverse: Gree protocol keys → our human-readable names + value converters
STATUS_MAP = {
    "Pow":          ("power",            ON_OFF_REVERSE),
    "Mod":          ("mode",             MODE_REVERSE),
    "SetTem":       ("temperature",      None),
    "TemUn":        ("temperature_unit", {0: "C", 1: "F"}),
    "WdSpd":        ("fan_speed",        FAN_REVERSE),
    "SwUpDn":       ("swing_vertical",   SWING_V_REVERSE),
    "SwingLfRig":   ("swing_horizontal", SWING_H_REVERSE),
    "Tur":          ("turbo",            ON_OFF_REVERSE),
    "Quiet":        ("quiet",            ON_OFF_REVERSE),
    "Lig":          ("light",            ON_OFF_REVERSE),
    "Health":       ("health",           ON_OFF_REVERSE),
    "Blo":          ("blow",             ON_OFF_REVERSE),
    "SwhSlp":       ("sleep",            ON_OFF_REVERSE),
    "SvSt":         ("energy_save",      ON_OFF_REVERSE),
    "StHt":         ("freeze_protect",   ON_OFF_REVERSE),
    "TemSen":       ("temperature_current", None),  # special: value - 40
    "TemRec":       ("temperature_half", None),
}

# All columns to request in a status read
STATUS_COLUMNS = [
    "Pow", "Mod", "SetTem", "WdSpd", "Air", "Blo", "Health",
    "SwhSlp", "Lig", "SwUpDn", "Quiet", "Tur", "StHt",
    "TemUn", "TemSen", "SwingLfRig", "SvSt", "TemRec",
]


class Gree(Device):
    """Gree / Tosot / Cooper&Hunter WiFi HVAC controller.
    
    Protocol: UDP port 7000, AES-128-ECB encryption.
    Works with any Gree-compatible unit on the local network.
    """
    
    DRIVER_NAME = "gree"
    
    def __init__(self, info: DeviceInfo):
        super().__init__(info)
        self._device_key = None
    
    # ── Discovery ─────────────────────────────────────────
    
    @classmethod
    def _discover_raw(cls, timeout: float = 3.0) -> List[DeviceInfo]:
        """Broadcast scan for Gree units on the network."""
        responses = udp_broadcast({"t": "scan"}, GREE_PORT, timeout=timeout)
        
        devices = []
        for resp, ip in responses:
            if "pack" not in resp:
                continue
            
            try:
                dev_data = decrypt(DEFAULT_KEY, resp["pack"])
            except Exception:
                continue
            
            if dev_data.get("t") != "dev":
                continue
            
            devices.append(DeviceInfo(
                id=dev_data.get("cid", ""),
                name=dev_data.get("name", "Gree AC"),
                ip=ip,
                port=GREE_PORT,
                brand=dev_data.get("brand", "gree"),
                model=dev_data.get("model", ""),
                firmware=dev_data.get("ver", ""),
                mac=dev_data.get("mac", ""),
                driver="gree",
            ))
        
        return devices
    
    # ── Direct connect ────────────────────────────────────
    
    @classmethod
    def connect(cls, ip: str, port: int = GREE_PORT) -> "Gree":
        """Connect directly to a Gree unit by IP address.
        
        Discovers the unit, binds, and returns a ready-to-use instance.
        
        Args:
            ip: The IP address of the Gree unit
            port: UDP port (default 7000)
            
        Returns:
            Bound Gree instance ready for commands
            
        Raises:
            ConnectionError: If no Gree unit responds at that IP
        """
        # Send a scan directly to this IP
        resp = udp_send(ip, port, {"t": "scan"}, timeout=3.0)
        if not resp or "pack" not in resp:
            raise ConnectionError(f"No Gree device at {ip}:{port}")
        
        try:
            dev_data = decrypt(DEFAULT_KEY, resp["pack"])
        except Exception as e:
            raise ConnectionError(f"Failed to decrypt response from {ip}: {e}")
        
        info = DeviceInfo(
            id=dev_data.get("cid", ""),
            name=dev_data.get("name", "Gree AC"),
            ip=ip,
            port=port,
            brand=dev_data.get("brand", "gree"),
            model=dev_data.get("model", ""),
            firmware=dev_data.get("ver", ""),
            mac=dev_data.get("mac", ""),
            driver="gree",
        )
        
        device = cls(info)
        device.bind()
        return device
    
    # ── Binding (key exchange) ────────────────────────────
    
    def bind(self) -> None:
        """Perform AES key exchange with the device.
        
        After binding, all communication uses the device-specific key
        instead of the default key.
        
        Raises:
            ConnectionError: If bind handshake fails
        """
        # Build bind request
        pack = encrypt(DEFAULT_KEY, {
            "mac": self.info.id,
            "t": "bind",
            "uid": 0,
        })
        
        msg = {
            "cid": "app",
            "i": 1,
            "t": "pack",
            "uid": 0,
            "tcid": self.info.id,
            "pack": pack,
        }
        
        resp = udp_send(self.info.ip, self.info.port, msg, timeout=3.0)
        if not resp or "pack" not in resp:
            raise ConnectionError(f"Bind failed: no response from {self.info.ip}")
        
        try:
            result = decrypt(DEFAULT_KEY, resp["pack"])
        except Exception as e:
            raise ConnectionError(f"Bind failed: decrypt error: {e}")
        
        if result.get("t") != "bindok" or "key" not in result:
            raise ConnectionError(f"Bind failed: unexpected response: {result}")
        
        self._device_key = result["key"]
        self._bound = True
    
    # ── Commands ──────────────────────────────────────────
    
    def set(self, **kwargs) -> None:
        """Set one or more parameters on the device.
        
        Args:
            power: "on" / "off"
            mode: "auto" / "cool" / "dry" / "fan" / "heat"
            temperature: 16-30 (Celsius)
            fan_speed: "auto" / "low" / "med_low" / "medium" / "med_high" / "high"
            swing_vertical: "off" / "full" / "up" / "mid_up" / "middle" / "mid_down" / "down"
            swing_horizontal: "off" / "full" / "left" / "mid_left" / "middle" / "mid_right" / "right"
            turbo: "on" / "off"
            quiet: "on" / "off"
            light: "on" / "off"
            health: "on" / "off"
            blow: "on" / "off"
            sleep: "on" / "off"
            energy_save: "on" / "off"
            freeze_protect: "on" / "off"
            
        Raises:
            RuntimeError: If device is not bound
            ValueError: If an unknown parameter is passed
        """
        self._ensure_bound()
        
        opt = []
        p = []
        
        for param_name, value in kwargs.items():
            if param_name not in PARAM_MAP:
                raise ValueError(
                    f"Unknown parameter '{param_name}'. "
                    f"Valid: {', '.join(PARAM_MAP.keys())}"
                )
            
            native_key, value_map = PARAM_MAP[param_name]
            
            if value_map is not None:
                if value not in value_map:
                    raise ValueError(
                        f"Invalid value '{value}' for '{param_name}'. "
                        f"Valid: {', '.join(str(v) for v in value_map.keys())}"
                    )
                native_value = value_map[value]
            else:
                native_value = int(value)
            
            opt.append(native_key)
            p.append(native_value)
        
        # Build and send command
        pack = encrypt(self._device_key, {
            "t": "cmd",
            "opt": opt,
            "p": p,
        })
        
        msg = {
            "cid": "app",
            "i": 0,
            "t": "pack",
            "uid": 0,
            "tcid": self.info.id,
            "pack": pack,
        }
        
        resp = udp_send(self.info.ip, self.info.port, msg, timeout=2.0)
        
        if resp and "pack" in resp:
            result = decrypt(self._device_key, resp["pack"])
            if result.get("r") != 200:
                raise RuntimeError(f"Command failed: {result}")
    
    # ── Status ────────────────────────────────────────────
    
    def status(self) -> DeviceStatus:
        """Read the current device status.
        
        Returns:
            DeviceStatus object with all readable parameters:
                status.power             → "on" / "off"
                status.mode              → "cool" / "heat" / etc
                status.temperature       → 22 (set temp in °C)
                status.temperature_current → 25 (room temp in °C)
                status.fan_speed         → "medium"
                status.swing_vertical    → "full"
                status.light             → "on"
                ... and more
        """
        self._ensure_bound()
        
        pack = encrypt(self._device_key, {
            "t": "status",
            "mac": self.info.id,
            "cols": STATUS_COLUMNS,
        })
        
        msg = {
            "cid": "app",
            "i": 0,
            "t": "pack",
            "uid": 0,
            "tcid": self.info.id,
            "pack": pack,
        }
        
        resp = udp_send(self.info.ip, self.info.port, msg, timeout=2.0)
        
        if not resp or "pack" not in resp:
            raise ConnectionError(f"No status response from {self.info.ip}")
        
        result = decrypt(self._device_key, resp["pack"])
        
        if result.get("t") != "dat":
            raise RuntimeError(f"Unexpected status response: {result}")
        
        # Parse cols + dat parallel arrays into a dict
        raw = dict(zip(result.get("cols", []), result.get("dat", [])))
        
        # Convert native keys/values to human-readable
        status_data = {}
        for native_key, native_value in raw.items():
            if native_key in STATUS_MAP:
                human_key, value_map = STATUS_MAP[native_key]
                
                # Special case: temperature sensor offset
                if native_key == "TemSen":
                    status_data[human_key] = native_value - 40
                elif value_map is not None:
                    status_data[human_key] = value_map.get(native_value, native_value)
                else:
                    status_data[human_key] = native_value
        
        return DeviceStatus(_data=status_data)
    
    # ── Helpers ───────────────────────────────────────────
    
    def _ensure_bound(self):
        """Ensure the device is bound. Auto-bind if not."""
        if not self._bound:
            self.bind()
    
    # ── Convenience methods ───────────────────────────────
    
    def on(self) -> None:
        """Turn the unit on."""
        self.set(power="on")
    
    def off(self) -> None:
        """Turn the unit off."""
        self.set(power="off")
    
    def cool(self, temperature: int, fan_speed: str = "auto") -> None:
        """Set cooling mode at a specific temperature.
        
        Args:
            temperature: Target temp in Celsius (16-30)
            fan_speed: "auto", "low", "medium", "high", etc.
        """
        self.set(power="on", mode="cool", temperature=temperature, fan_speed=fan_speed)
    
    def heat(self, temperature: int, fan_speed: str = "auto") -> None:
        """Set heating mode at a specific temperature."""
        self.set(power="on", mode="heat", temperature=temperature, fan_speed=fan_speed)
    
    def fan_only(self, fan_speed: str = "auto") -> None:
        """Set fan-only mode (no heating or cooling)."""
        self.set(power="on", mode="fan", fan_speed=fan_speed)
    
    def room_temperature(self) -> int:
        """Get the current room temperature in Celsius."""
        return self.status().temperature_current
