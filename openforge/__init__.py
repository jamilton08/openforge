"""
OpenForge — Open Source IoT Device Control Library

Control smart devices on your local network with Python.
No cloud, no accounts, no vendor apps. Just code.

    from openforge import Gree

    units = Gree.discover()
    ac = units[0]
    ac.set(power="on", mode="cool", temperature=72)
    print(ac.status())

Supported devices:
    - Gree / Tosot / Cooper&Hunter HVAC (full support)
    - Tuya / Smart Life (coming soon)
    - TP-Link Kasa (coming soon)
    - Shelly (coming soon)

GitHub: https://github.com/wyzcon/openforge
License: MIT
"""

__version__ = "0.1.0"
__author__ = "Jonathan Cruz"

from openforge.drivers.gree import Gree

__all__ = [
    "Gree",
]
