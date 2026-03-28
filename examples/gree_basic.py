"""
Basic Gree AC control example.

Discovers all Gree units on your network, connects to the first one,
and demonstrates reading status and sending commands.

Requirements:
    pip install openforge
"""

from openforge import Gree

# ── Discover all Gree units on the network ────────────────
print("Scanning for Gree devices...")
units = Gree.discover()

if not units:
    print("No Gree devices found. Make sure you're on the same WiFi network.")
    exit(1)

print(f"Found {len(units)} device(s):\n")
for i, ac in enumerate(units):
    print(f"  [{i}] {ac.name} — {ac.ip} (id: {ac.id})")

# ── Connect to the first unit ─────────────────────────────
ac = units[0]
print(f"\nUsing: {ac.name}")

# ── Read current status ───────────────────────────────────
status = ac.status()
print(f"\nCurrent status:")
print(f"  Power:     {status.power}")
print(f"  Mode:      {status.mode}")
print(f"  Set temp:  {status.temperature}°C")
print(f"  Room temp: {status.temperature_current}°C")
print(f"  Fan speed: {status.fan_speed}")
print(f"  Swing:     {status.swing_vertical}")
print(f"  Light:     {status.light}")

# ── Send commands ─────────────────────────────────────────
# Turn on, cool mode, 22°C
ac.set(power="on", mode="cool", temperature=22, fan_speed="medium")
print("\nSet: cool mode, 22°C, medium fan")

# Or use convenience methods
# ac.cool(22)           # cool at 22°C, auto fan
# ac.heat(25, "low")    # heat at 25°C, low fan
# ac.off()              # turn off

# ── Read updated status ───────────────────────────────────
import time
time.sleep(2)
status = ac.status()
print(f"\nUpdated: {status.mode} at {status.temperature}°C, fan={status.fan_speed}")
