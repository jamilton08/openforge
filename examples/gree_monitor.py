"""
Monitor room temperature from Gree AC units.

Reads the built-in temperature sensor every 30 seconds
and prints the readings. Useful for logging or automation.
"""

import time
from openforge import Gree

# Connect to a specific unit
ac = Gree.connect("192.168.1.50")
print(f"Monitoring: {ac.name}\n")

while True:
    try:
        status = ac.status()
        temp = status.temperature_current
        mode = status.mode
        power = status.power
        
        timestamp = time.strftime("%H:%M:%S")
        print(f"[{timestamp}] Room: {temp}°C | Set: {status.temperature}°C | "
              f"Mode: {mode} | Power: {power}")
        
    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] Error: {e}")
    
    time.sleep(30)
