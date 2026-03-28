"""
Control multiple Gree units at once.

Useful for whole-home HVAC management.
"""

from openforge import Gree

# Discover all units
units = Gree.discover()

# Turn them all off
for ac in units:
    ac.off()
    print(f"Turned off: {ac.name}")

# Or set them all to the same temperature
for ac in units:
    ac.cool(22, fan_speed="auto")
    print(f"Set {ac.name} to cool 22°C")

# Or control specific ones by IP
bedroom = Gree.connect("192.168.1.50")
living_room = Gree.connect("192.168.1.51")

bedroom.cool(20, "low")       # quiet and cool for sleeping
living_room.cool(23, "medium") # comfortable for the living room
