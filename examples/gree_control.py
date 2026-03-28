#!/usr/bin/env python3
"""
Example: Discover and control a Gree air conditioner.

Usage:
    python gree_control.py discover
    python gree_control.py status 192.168.1.50
    python gree_control.py cool 192.168.1.50 72
    python gree_control.py off 192.168.1.50
"""

import sys
import logging
from openforge import Gree

logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")


def discover():
    """Find all Gree units on the network."""
    print("Scanning for Gree devices...\n")
    units = Gree.discover()

    if not units:
        print("No devices found. Make sure you're on the same WiFi network.")
        return

    for i, ac in enumerate(units):
        print(f"  [{i}] {ac.info.name}")
        print(f"      IP:       {ac.info.ip}")
        print(f"      ID:       {ac.info.id}")
        print(f"      Brand:    {ac.info.brand}")
        print(f"      Firmware: {ac.info.firmware}")
        print()


def get_status(ip: str):
    """Read status from a specific unit."""
    ac = Gree.connect(ip)
    status = ac.status()

    print(f"\n{ac.info.name} ({ip})")
    print("-" * 40)
    for key, value in status.to_dict().items():
        print(f"  {key:25s} {value}")


def set_cool(ip: str, temp: int):
    """Set cooling mode."""
    ac = Gree.connect(ip)
    ac.cool(temperature=temp)
    print(f"Set {ac.info.name} to cool at {temp}°C")


def turn_off(ip: str):
    """Turn off the unit."""
    ac = Gree.connect(ip)
    ac.off()
    print(f"Turned off {ac.info.name}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "discover":
        discover()
    elif cmd == "status" and len(sys.argv) >= 3:
        get_status(sys.argv[2])
    elif cmd == "cool" and len(sys.argv) >= 4:
        set_cool(sys.argv[2], int(sys.argv[3]))
    elif cmd == "off" and len(sys.argv) >= 3:
        turn_off(sys.argv[2])
    else:
        print(__doc__)
